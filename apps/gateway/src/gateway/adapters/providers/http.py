"""Hardened HTTP egress for the provider adapters (D1-07).

``build_http_client`` is the only factory for the ``httpx.Client`` that talks to providers
(INV-07). Endpoints are constants in the adapter modules, never configuration or client input.
Rules from docs/design/providers/port-provider-adapter-und-fehlerklassen.md (P-05 to P-16):
no redirects (a 3xx is an error and ``Location`` is never read), TLS verification on, no proxy
or certificate settings from the environment, no cookies, no retries, explicit timeouts, a
response size cap enforced while streaming, error bodies are never read, and library
exceptions are translated into ``ProviderError`` without chaining. Nothing here logs.

Total deadline (INV-36, P-10; security review egress-providers-03): ``send`` puts the whole
exchange under one deadline of ``timeout_s``. The transport (``gw_inference.transport``)
bounds connect, TLS handshake, writes and every read of headers and body by the time left
and refuses more than ``MAX_INTERIM_RESPONSES`` interim (1xx) answers; on overrun httpcore
closes the connection and ``send`` reports ``deadline_exceeded`` (or ``connect_timeout``
before anything was sent). Only the system resolver runs outside the deadline (its own time
limits apply); the deadline is checked again right after it.
"""

from __future__ import annotations

import json
import logging
import math
import re
import socket
import ssl
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from http.cookiejar import Cookie, CookieJar, DefaultCookiePolicy
from typing import Any, Final
from urllib.request import Request

import httpx
from gw_inference.transport import CallBudget, DeadlineTransport, deadline_scope

from gateway.domain.providers import (
    MAX_TOKEN_COUNT,
    CanonicalRequest,
    ProviderError,
    ProviderReason,
)
from gateway.domain.stores import ProviderSecretStore

MAX_RESPONSE_BYTES: Final = 1024 * 1024
MAX_REQUEST_BYTES: Final = 1024 * 1024
#: Upper bound for the answer text (A-CAN-06). The plausibility bound for token counts
#: (A-CAN-07) is ``MAX_TOKEN_COUNT`` of the domain, which the data path checks as well.
MAX_RESPONSE_CHARS: Final = 65_536
#: Output token limit of the data plane (Master section 06).
MAX_OUTPUT_TOKENS: Final = 2048
MAX_JSON_DEPTH: Final = 32
CONNECT_TIMEOUT_S: Final = 5.0
POOL_TIMEOUT_S: Final = 5.0
#: Fixed, neutral user agent without tenant, user or version details (P-08).
USER_AGENT: Final = "gateway-ai"
#: The only egress targets (INV-07). Adapters use these constants; ``send`` refuses any other.
OPENAI_CHAT_COMPLETIONS_URL: Final = "https://api.openai.com/v1/chat/completions"
ANTHROPIC_MESSAGES_URL: Final = "https://api.anthropic.com/v1/messages"
EGRESS_ALLOWLIST: Final = frozenset({OPENAI_CHAT_COMPLETIONS_URL, ANTHROPIC_MESSAGES_URL})

_MODEL_ID: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
_API_KEY: Final = re.compile(r"[\x21-\x7e]{8,4096}")
_ROLES: Final = frozenset({"user", "assistant"})


@dataclass(frozen=True, slots=True)
class OutboundRequest:
    """Fully built wire request. Created by an adapter, sent unchanged, never logged."""

    url: str
    headers: Mapping[str, str] = field(repr=False)
    body: bytes = field(repr=False)


class _NoCookiesPolicy(DefaultCookiePolicy):
    """Cookie policy that neither stores nor returns any cookie."""

    def set_ok(self, cookie: Cookie, request: Request) -> bool:
        return False

    def return_ok(self, cookie: Cookie, request: Request) -> bool:
        return False


def _quiet_library_loggers() -> None:
    # httpx logs URL and status at INFO; keep the library below the level that emits them.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)


def check_timeout(timeout_s: float) -> None:
    """A call without a finite, positive deadline is a configuration error (nothing sent)."""
    if (
        isinstance(timeout_s, bool)
        or not isinstance(timeout_s, int | float)
        or not math.isfinite(timeout_s)
        or timeout_s <= 0
    ):
        raise ProviderError(ProviderReason.CONFIG_INVALID)


def request_timeout(timeout_s: float) -> httpx.Timeout:
    """Per-phase timeouts derived from the time left (``timeout_s``). The transport bounds
    each operation further by the deadline of the call, so the phases never add up beyond
    it."""
    check_timeout(timeout_s)
    return httpx.Timeout(
        timeout_s,
        connect=min(CONNECT_TIMEOUT_S, timeout_s),
        pool=min(POOL_TIMEOUT_S, timeout_s),
    )


def build_http_client(
    *, timeout_s: float, transport: httpx.BaseTransport | None = None
) -> httpx.Client:
    """The hardened client for provider egress. ``transport`` exists for tests only."""
    _quiet_library_loggers()
    if transport is None:
        transport = DeadlineTransport(
            verify=True,
            limits=httpx.Limits(
                max_connections=20, max_keepalive_connections=10, keepalive_expiry=30.0
            ),
        )
    return httpx.Client(
        transport=transport,
        timeout=request_timeout(timeout_s),
        follow_redirects=False,
        max_redirects=0,
        verify=True,
        trust_env=False,
        cookies=CookieJar(policy=_NoCookiesPolicy()),
        headers={
            "Accept": "application/json",
            "Accept-Encoding": "identity",
            "User-Agent": USER_AGENT,
        },
    )


def json_headers(extra: Mapping[str, str]) -> dict[str, str]:
    """Closed header set of every provider call plus the adapter's auth and protocol headers."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Accept-Encoding": "identity",
        "User-Agent": USER_AGENT,
    }
    headers.update(extra)
    return headers


def encode_payload(payload: Mapping[str, object]) -> bytes:
    """Deterministic UTF-8 JSON (fixed field order, no NaN). Unencodable text is not sent."""
    try:
        body = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (UnicodeEncodeError, ValueError, TypeError):
        body = b""
    if not body or len(body) > MAX_REQUEST_BYTES:
        raise ProviderError(ProviderReason.CAPABILITY_UNSUPPORTED)
    return body


# --- Shared request checks (before any connection is opened) ---------------------------------


def is_valid_model_id(value: object) -> bool:
    return isinstance(value, str) and _MODEL_ID.fullmatch(value) is not None


def check_canonical_request(request: CanonicalRequest) -> None:
    """Reject requests no adapter may send: ``CONFIG_INVALID`` or ``CAPABILITY_UNSUPPORTED``."""
    if not is_valid_model_id(request.provider_model):
        raise ProviderError(ProviderReason.CONFIG_INVALID)
    tokens = request.max_tokens
    if isinstance(tokens, bool) or not isinstance(tokens, int):
        raise ProviderError(ProviderReason.CAPABILITY_UNSUPPORTED)
    if not 1 <= tokens <= MAX_OUTPUT_TOKENS:
        raise ProviderError(ProviderReason.CAPABILITY_UNSUPPORTED)
    if not request.messages:
        raise ProviderError(ProviderReason.CAPABILITY_UNSUPPORTED)
    for message in request.messages:
        if message.role not in _ROLES or not isinstance(message.content, str):
            raise ProviderError(ProviderReason.CAPABILITY_UNSUPPORTED)


def load_api_key(secrets: ProviderSecretStore, provider_id: str) -> str:
    """Read the provider key at call time. Missing or malformed: nothing is sent."""
    try:
        key = secrets.get(provider_id)
    except Exception:  # noqa: BLE001 - any secret store failure means: no credential
        key = None
    if key is None or _API_KEY.fullmatch(key) is None:
        raise ProviderError(ProviderReason.CREDENTIAL_UNAVAILABLE)
    return key


# --- Sending -----------------------------------------------------------------------------------


_STATUS_CLASS_REASONS: Final = {
    3: ProviderReason.REDIRECT_REFUSED,
    4: ProviderReason.UPSTREAM_REJECTED,
    5: ProviderReason.UPSTREAM_UNAVAILABLE,
}


def status_reason(status: int) -> ProviderReason | None:
    """Reason for a non-200 status line; ``None`` only for 200."""
    if status == 200:
        return None
    if status in (401, 403):
        return ProviderReason.UPSTREAM_AUTH_FAILED
    if status == 429:
        return ProviderReason.UPSTREAM_RATE_LIMITED
    return _STATUS_CLASS_REASONS.get(status // 100, ProviderReason.RESPONSE_UNSUPPORTED)


def _status_or_none(status: int) -> int | None:
    return status if 100 <= status <= 599 else None


def _connect_failure(exc: BaseException) -> ProviderReason:
    """Classify a connect error by its cause chain (DNS, TLS, other)."""
    current: BaseException | None = exc
    for _ in range(10):
        if current is None:
            break
        if isinstance(current, ssl.SSLError):
            return ProviderReason.TLS_FAILED
        if isinstance(current, socket.gaierror):
            return ProviderReason.DNS_FAILED
        current = current.__cause__ or current.__context__
    return ProviderReason.CONNECT_FAILED


def _timeout_reason(budget: CallBudget) -> ProviderReason:
    """A timeout after sending: the total deadline, or the per-phase read timeout."""
    if budget.overrun or budget.remaining() <= 0:
        return ProviderReason.DEADLINE_EXCEEDED
    return ProviderReason.READ_TIMEOUT


def _read_body(response: httpx.Response, budget: CallBudget) -> bytes:
    deadline = budget.deadline
    status = response.status_code
    upstream = _status_or_none(status)
    rejected = status_reason(status)
    if rejected is not None:
        # The body of an error answer is never read (ÄV-4); Location is never looked at.
        raise ProviderError(rejected, upstream_status=upstream)
    if time.monotonic() > deadline:
        raise ProviderError(ProviderReason.DEADLINE_EXCEEDED, upstream_status=upstream)
    media_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise ProviderError(ProviderReason.RESPONSE_NOT_JSON, upstream_status=upstream)
    encoding = response.headers.get("content-encoding", "identity").strip().lower()
    if encoding not in ("", "identity"):
        # Compressed bodies are refused instead of decompressed (no decompression bombs).
        raise ProviderError(ProviderReason.RESPONSE_UNSUPPORTED, upstream_status=upstream)
    declared = response.headers.get("content-length", "").strip()
    if declared.isdigit() and int(declared) > MAX_RESPONSE_BYTES:
        raise ProviderError(ProviderReason.RESPONSE_TOO_LARGE, upstream_status=upstream)

    buffer = bytearray()
    reason: ProviderReason | None = None
    try:
        # Identity encoding is checked above, so these are the raw bytes as sent.
        for chunk in response.iter_bytes():
            buffer += chunk
            if len(buffer) > MAX_RESPONSE_BYTES:
                reason = ProviderReason.RESPONSE_TOO_LARGE
                break
            if time.monotonic() > deadline:
                reason = ProviderReason.DEADLINE_EXCEEDED
                break
    except httpx.TimeoutException:
        reason = _timeout_reason(budget)
    except httpx.TransportError:
        reason = ProviderReason.RESPONSE_TRUNCATED
    except Exception:  # noqa: BLE001 - fail closed, the cause is not exposed
        reason = ProviderReason.UNCLASSIFIED
    if reason is not None:
        raise ProviderError(reason, upstream_status=upstream)
    return bytes(buffer)


def send(client: httpx.Client, outbound: OutboundRequest, *, timeout_s: float) -> bytes:
    """Exactly one POST without retry or redirect. Returns the buffered body of a 200 JSON
    answer; every other outcome raises ``ProviderError`` (never chained to the library error,
    which may carry address, headers or body)."""
    timeout = request_timeout(timeout_s)
    if outbound.url not in EGRESS_ALLOWLIST:
        raise ProviderError(ProviderReason.EGRESS_DENIED)
    if len(outbound.body) > MAX_REQUEST_BYTES:
        raise ProviderError(ProviderReason.CAPABILITY_UNSUPPORTED)
    reason: ProviderReason
    with deadline_scope(time.monotonic() + timeout_s) as budget:
        try:
            with client.stream(
                "POST",
                outbound.url,
                content=outbound.body,
                headers=dict(outbound.headers),
                timeout=timeout,
                follow_redirects=False,
            ) as response:
                return _read_body(response, budget)
        except ProviderError:
            raise
        except httpx.ConnectTimeout:
            # Includes a deadline reached while connecting or in the TLS handshake: not sent.
            reason = ProviderReason.CONNECT_TIMEOUT
        except httpx.PoolTimeout:
            # Waiting for a pooled connection: nothing was sent; internal wait, hence no 504.
            reason = ProviderReason.CONNECT_FAILED
        except httpx.TimeoutException:
            # Write or read timeout: bytes may have left, the send state is unknown.
            reason = _timeout_reason(budget)
        except httpx.ConnectError as exc:
            reason = _connect_failure(exc)
        except httpx.TransportError:
            reason = (
                ProviderReason.RESPONSE_UNSUPPORTED
                if budget.interim_limit_hit
                else ProviderReason.CONNECTION_LOST
            )
        except Exception:  # noqa: BLE001 - unknown failure: fail closed as unclassified
            reason = ProviderReason.UNCLASSIFIED
    raise ProviderError(reason)


# --- Parsing -----------------------------------------------------------------------------------


class _DuplicateKeyError(ValueError):
    pass


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKeyError
        result[key] = value
    return result


def _reject_constant(_: str) -> Any:
    raise ValueError


def _depth(value: Any, level: int = 0) -> int:
    if level > MAX_JSON_DEPTH:
        return level
    if isinstance(value, dict):
        return max((_depth(v, level + 1) for v in value.values()), default=level + 1)
    if isinstance(value, list):
        return max((_depth(v, level + 1) for v in value), default=level + 1)
    return level


def parse_json_object(raw: bytes) -> dict[str, Any]:
    """Strict parse: UTF-8, no duplicate keys, no NaN or Infinity, bounded depth, object root."""
    reason: ProviderReason | None = None
    value: Any = None
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicates,
            parse_constant=_reject_constant,
        )
    except (UnicodeDecodeError, ValueError, RecursionError):
        reason = ProviderReason.RESPONSE_NOT_JSON
    if reason is None and (not isinstance(value, dict) or _depth(value) > MAX_JSON_DEPTH):
        reason = ProviderReason.RESPONSE_SCHEMA
    if reason is not None:
        raise ProviderError(reason)
    result: dict[str, Any] = value
    return result


def is_present(value: object) -> bool:
    """True for anything but ``None`` and empty strings, lists or objects."""
    return value is not None and value not in ("", [], {})


def token_count(value: object) -> int | None:
    """A plausible non-negative integer token count, else ``None``."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if not 0 <= value <= MAX_TOKEN_COUNT:
        return None
    return value


def check_answer_text(text: str) -> str:
    """The answer must be valid Unicode text within the size bound; it is never altered."""
    if len(text) > MAX_RESPONSE_CHARS:
        raise ProviderError(ProviderReason.RESPONSE_TOO_LARGE)
    valid = True
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        # Raised outside the handler: the encode error holds the text and must not be chained.
        valid = False
    if not valid:
        raise ProviderError(ProviderReason.RESPONSE_SCHEMA)
    return text
