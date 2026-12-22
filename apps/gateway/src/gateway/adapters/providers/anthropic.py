"""Anthropic Messages adapter (D1-07).

Spec: docs/providers/anthropic/adapter-spezifikation.md. Fixed endpoint and pinned API version
(H2), key in ``x-api-key`` (OP-1), payload rebuilt from a closed field list without system
prompt, tools or sampling fields. Consecutive messages of the same role are left as they are:
the provider combines them itself (R5). The first and the last message must have the role
``user`` (R6); otherwise nothing is sent.

Answer: only ``text`` blocks are used and concatenated without separator. ``thinking`` and
``redacted_thinking`` blocks are discarded and never leave the adapter (spec 6.2, AV-4); every
other block type (tool use, server tools, unknown) blocks the answer. An answer without text
is a schema error, also when the output limit cut it off (spec 6.3), as in the OpenAI adapter.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

import httpx

from gateway.adapters.providers.http import (
    ANTHROPIC_MESSAGES_URL,
    OutboundRequest,
    check_answer_text,
    check_canonical_request,
    check_timeout,
    encode_payload,
    is_present,
    json_headers,
    load_api_key,
    parse_json_object,
    send,
    token_count,
)
from gateway.domain.providers import (
    CanonicalRequest,
    CanonicalResponse,
    FinishReason,
    ProviderError,
    ProviderReason,
    TokenUsage,
)
from gateway.domain.stores import ProviderSecretStore

ANTHROPIC_PROVIDER_ID: Final = "anthropic"
#: API version pinned per adapter release (spec section 3, H2).
ANTHROPIC_API_VERSION: Final = "2026-10-21"
#: Closed set of outgoing body fields; a test compares the received body against it.
ANTHROPIC_PAYLOAD_FIELDS: Final = frozenset({"model", "max_tokens", "messages", "stream"})
_DISCARDED_BLOCKS: Final = frozenset({"thinking", "redacted_thinking"})
#: ``stop_sequence`` counts as a regular end: the adapter never sends stop sequences.
_STOP_REASONS: Final[Mapping[str, FinishReason]] = {
    "end_turn": "stop",
    "stop_sequence": "stop",
    "max_tokens": "length",
    "model_context_window_exceeded": "length",
}


def _schema_error() -> ProviderError:
    return ProviderError(ProviderReason.RESPONSE_SCHEMA)


def _unsupported() -> ProviderError:
    return ProviderError(ProviderReason.RESPONSE_UNSUPPORTED)


def _usage(data: Mapping[str, Any]) -> TokenUsage:
    """Input is the sum of the three input counters (``null`` counts as 0, spec 6.4)."""
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return TokenUsage()
    output = token_count(usage.get("output_tokens"))
    inputs = [token_count(usage.get("input_tokens"))]
    for name in ("cache_creation_input_tokens", "cache_read_input_tokens"):
        value = usage.get(name)
        inputs.append(0 if value is None else token_count(value))
    if output is None or any(value is None for value in inputs):
        return TokenUsage()
    total = sum(value for value in inputs if value is not None)
    if token_count(total) is None:
        return TokenUsage()
    return TokenUsage(input_tokens=total, output_tokens=output)


def parse_message(data: Mapping[str, Any]) -> CanonicalResponse:
    """Strict mapping of a buffered Messages API body (spec section 6).

    A refused message (no text, refusal, tool use, ...) keeps the provider's token counts on
    the ``ProviderError``: the provider bills them. A body that is not an assistant message
    carries none.
    """
    if data.get("type") != "message" or data.get("role") != "assistant":
        raise _schema_error()
    try:
        return _parse_content(data)
    except ProviderError as exc:
        refused = exc
    # Raised outside the handler, so the error is not chained to the first one.
    raise refused.with_usage(_usage(data))


def _parse_content(data: Mapping[str, Any]) -> CanonicalResponse:
    content = data.get("content")
    if not isinstance(content, list):
        raise _schema_error()
    parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            raise _schema_error()
        block_type = block.get("type")
        if block_type == "text":
            text = block.get("text")
            if not isinstance(text, str):
                raise _schema_error()
            if is_present(block.get("citations")):
                raise _unsupported()
            parts.append(text)
        elif not isinstance(block_type, str) or block_type not in _DISCARDED_BLOCKS:
            # Unknown block types, also non-string ones (a list or an object is unhashable).
            raise _unsupported()

    stop_reason = data.get("stop_reason")
    if not isinstance(stop_reason, str):
        raise _schema_error()
    finish_reason = _STOP_REASONS.get(stop_reason)
    if finish_reason is None:
        # tool_use, pause_turn, refusal and unknown values.
        raise _unsupported()
    text = check_answer_text("".join(parts))
    if not text:
        # An empty answer is indistinguishable from a filtered one (OP-3, option B). The same
        # holds at the output limit, where a thinking phase may have used up the whole limit.
        raise _schema_error()
    return CanonicalResponse(text=text, finish_reason=finish_reason, usage=_usage(data))


def _check_roles(request: CanonicalRequest) -> None:
    if request.messages[0].role != "user" or request.messages[-1].role != "user":
        raise ProviderError(ProviderReason.CAPABILITY_UNSUPPORTED)


class AnthropicAdapter:
    """``ProviderPort`` for Anthropic. Holds no request state and no key between calls."""

    def __init__(
        self,
        *,
        client: httpx.Client,
        secrets: ProviderSecretStore,
        provider_id: str = ANTHROPIC_PROVIDER_ID,
    ) -> None:
        self._client = client
        self._secrets = secrets
        self._provider_id = provider_id

    @property
    def provider_id(self) -> str:
        return self._provider_id

    def build_request(self, request: CanonicalRequest, api_key: str) -> OutboundRequest:
        """Pure: same input, same bytes. Only allowlisted fields, model id from the route."""
        check_canonical_request(request)
        _check_roles(request)
        payload: dict[str, object] = {
            "model": request.provider_model,
            "max_tokens": request.max_tokens,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": False,
        }
        return OutboundRequest(
            url=ANTHROPIC_MESSAGES_URL,
            headers=json_headers(
                {"x-api-key": api_key, "anthropic-version": ANTHROPIC_API_VERSION}
            ),
            body=encode_payload(payload),
        )

    def parse_response(self, body: bytes) -> CanonicalResponse:
        return parse_message(parse_json_object(body))

    def complete(self, request: CanonicalRequest, *, timeout_s: float) -> CanonicalResponse:
        check_timeout(timeout_s)
        check_canonical_request(request)
        _check_roles(request)
        api_key = load_api_key(self._secrets, self._provider_id)
        outbound = self.build_request(request, api_key)
        del api_key
        return self.parse_response(send(self._client, outbound, timeout_s=timeout_s))

    def __repr__(self) -> str:
        return f"AnthropicAdapter(provider_id={self._provider_id!r})"
