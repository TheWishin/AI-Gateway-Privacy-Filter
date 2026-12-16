"""OpenAI Chat Completions adapter (D1-07).

Spec: docs/providers/openai/adapter-spezifikation.md. Fixed endpoint, payload rebuilt from a
closed field list, strict parsing of exactly one text answer. ``n`` is never sent (newer models
reject an explicit ``n``, spec section 6); ``store`` is always ``false`` (R6); the output limit
uses ``max_completion_tokens`` because ``max_tokens`` is deprecated there (spec 4.2).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

import httpx

from gateway.adapters.providers.http import (
    OPENAI_CHAT_COMPLETIONS_URL,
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

OPENAI_PROVIDER_ID: Final = "openai"
#: Closed set of outgoing body fields; a test compares the received body against it.
OPENAI_PAYLOAD_FIELDS: Final = frozenset(
    {"model", "messages", "max_completion_tokens", "store", "stream"}
)
#: Message fields the adapter knows; any other non-empty field blocks the answer (A13).
_KNOWN_MESSAGE_FIELDS: Final = frozenset(
    {"role", "content", "refusal", "annotations", "audio", "function_call", "tool_calls"}
)
_FINISH_REASONS: Final[Mapping[str, FinishReason]] = {"stop": "stop", "length": "length"}


def _schema_error() -> ProviderError:
    return ProviderError(ProviderReason.RESPONSE_SCHEMA)


def _unsupported() -> ProviderError:
    return ProviderError(ProviderReason.RESPONSE_UNSUPPORTED)


def _usage(data: Mapping[str, Any]) -> TokenUsage:
    """Provider token counts if both are plausible, else zero (the answer stays valid)."""
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return TokenUsage()
    prompt = token_count(usage.get("prompt_tokens"))
    completion = token_count(usage.get("completion_tokens"))
    if prompt is None or completion is None:
        return TokenUsage()
    return TokenUsage(input_tokens=prompt, output_tokens=completion)


def parse_chat_completion(data: Mapping[str, Any]) -> CanonicalResponse:
    """Strict mapping of a buffered Chat Completions body (spec 5 and 7).

    A refused chat completion (empty, filtered, tool call, ...) keeps the provider's token
    counts on the ``ProviderError``: the provider bills them. A body that is not a chat
    completion carries none.
    """
    if data.get("object") != "chat.completion":
        raise _schema_error()
    try:
        return _parse_choice(data)
    except ProviderError as exc:
        refused = exc
    # Raised outside the handler, so the error is not chained to the first one.
    raise refused.with_usage(_usage(data))


def _parse_choice(data: Mapping[str, Any]) -> CanonicalResponse:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise _schema_error()
    if len(choices) != 1:
        raise _unsupported()
    choice = choices[0]
    if not isinstance(choice, dict):
        raise _schema_error()
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise _schema_error()
    if any(is_present(message.get(name)) for name in ("tool_calls", "function_call", "audio")):
        raise _unsupported()
    if is_present(message.get("annotations")) or message.get("refusal") is not None:
        raise _unsupported()
    if any(
        name not in _KNOWN_MESSAGE_FIELDS and is_present(value) for name, value in message.items()
    ):
        raise _unsupported()

    finish = choice.get("finish_reason")
    if not isinstance(finish, str):
        raise _schema_error()
    finish_reason = _FINISH_REASONS.get(finish)
    if finish_reason is None:
        # tool_calls, function_call, content_filter and unknown values.
        raise _unsupported()

    content = message.get("content")
    if content is None or content == "":
        raise _schema_error()
    if not isinstance(content, str):
        raise _unsupported()
    text = check_answer_text(content)
    return CanonicalResponse(text=text, finish_reason=finish_reason, usage=_usage(data))


class OpenAIAdapter:
    """``ProviderPort`` for OpenAI. Holds no request state and no key between calls."""

    def __init__(
        self,
        *,
        client: httpx.Client,
        secrets: ProviderSecretStore,
        provider_id: str = OPENAI_PROVIDER_ID,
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
        payload: dict[str, object] = {
            "model": request.provider_model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "max_completion_tokens": request.max_tokens,
            "store": False,
            "stream": False,
        }
        return OutboundRequest(
            url=OPENAI_CHAT_COMPLETIONS_URL,
            headers=json_headers({"Authorization": f"Bearer {api_key}"}),
            body=encode_payload(payload),
        )

    def parse_response(self, body: bytes) -> CanonicalResponse:
        return parse_chat_completion(parse_json_object(body))

    def complete(self, request: CanonicalRequest, *, timeout_s: float) -> CanonicalResponse:
        check_timeout(timeout_s)
        check_canonical_request(request)
        api_key = load_api_key(self._secrets, self._provider_id)
        outbound = self.build_request(request, api_key)
        del api_key
        return self.parse_response(send(self._client, outbound, timeout_s=timeout_s))

    def __repr__(self) -> str:
        return f"OpenAIAdapter(provider_id={self._provider_id!r})"
