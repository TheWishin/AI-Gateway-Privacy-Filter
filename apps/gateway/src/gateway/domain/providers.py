"""Provider port (interface I-3, frozen with D1-02).

Detail design: docs/design/providers/ (canonical model, port and error classes). D1 cut:
synchronous calls, no retry, no fallback, no streaming, no tools.

Deliberate deviation of the D1-02 freeze from docs/backlog/release-d1-demo.md section 4 (I-3):
the port is ``complete(request, *, timeout_s)`` instead of ``complete(payload, auth, deadline)``.
The credential never travels through the API layer: ``build_provider_registry`` receives the
``ProviderSecretStore`` and binds it to each port. The deadline is the total timeout in seconds.
The ``ProviderAdapter`` split (``build_request``, ``send``, ``parse_response``) is the internal
structure of each adapter in ticket D1-07, not a frozen contract.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final, Literal, Protocol, runtime_checkable

Role = Literal["user", "assistant"]
FinishReason = Literal["stop", "length"]


@dataclass(frozen=True, slots=True)
class CanonicalMessage:
    role: Role
    content: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class CanonicalRequest:
    """Provider-neutral request. Built only from the transformed, rechecked texts."""

    request_id: str  # binding for logs; never transmitted to the provider
    provider_model: str
    messages: tuple[CanonicalMessage, ...]
    max_tokens: int


#: Plausibility bound for token counts (A-CAN-07). The adapters count a larger, negative or
#: non-integer count as 0; the data path refuses a port answer whose ``TokenUsage`` breaks it.
MAX_TOKEN_COUNT: Final = 10_000_000


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True, slots=True)
class CanonicalResponse:
    """Completely buffered and schema-checked answer of a provider."""

    text: str = field(repr=False)
    finish_reason: FinishReason
    usage: TokenUsage = TokenUsage()


class ProviderReason(StrEnum):
    """Closed set of internal reason codes (docs/design/providers/ section 5.2)."""

    CONFIG_INVALID = "config_invalid"
    CREDENTIAL_UNAVAILABLE = "credential_unavailable"
    CAPABILITY_UNSUPPORTED = "capability_unsupported"
    EGRESS_DENIED = "egress_denied"
    DNS_FAILED = "dns_failed"
    CONNECT_FAILED = "connect_failed"
    TLS_FAILED = "tls_failed"
    CONNECT_TIMEOUT = "connect_timeout"
    CONNECTION_LOST = "connection_lost"
    READ_TIMEOUT = "read_timeout"
    DEADLINE_EXCEEDED = "deadline_exceeded"
    REDIRECT_REFUSED = "redirect_refused"
    UPSTREAM_AUTH_FAILED = "upstream_auth_failed"
    UPSTREAM_REJECTED = "upstream_rejected"
    UPSTREAM_RATE_LIMITED = "upstream_rate_limited"
    UPSTREAM_UNAVAILABLE = "upstream_unavailable"
    RESPONSE_TOO_LARGE = "response_too_large"
    RESPONSE_TRUNCATED = "response_truncated"
    RESPONSE_NOT_JSON = "response_not_json"
    RESPONSE_SCHEMA = "response_schema"
    RESPONSE_UNSUPPORTED = "response_unsupported"
    UNCLASSIFIED = "unclassified"


TIMEOUT_REASONS: Final = frozenset(
    {ProviderReason.CONNECT_TIMEOUT, ProviderReason.READ_TIMEOUT, ProviderReason.DEADLINE_EXCEEDED}
)
NOT_SENT_REASONS: Final = frozenset(
    {
        ProviderReason.CONFIG_INVALID,
        ProviderReason.CREDENTIAL_UNAVAILABLE,
        ProviderReason.CAPABILITY_UNSUPPORTED,
        ProviderReason.EGRESS_DENIED,
        ProviderReason.DNS_FAILED,
        ProviderReason.CONNECT_FAILED,
        ProviderReason.TLS_FAILED,
        ProviderReason.CONNECT_TIMEOUT,
    }
)


class ProviderError(Exception):
    """Carries an enumerable reason only, never upstream text or the request.

    ``usage`` holds the token counts the provider reported in an answer that was read but
    refused (for example empty, filtered or not a plain text answer): the provider bills them
    although the client gets an error. ``None`` if no answer was read or it had no plausible
    counts; such failures count 0 tokens. The data path ignores it for a reason that means
    not sent (``dispatched`` false): nothing was sent, so nothing can be billed.
    """

    def __init__(
        self,
        reason: ProviderReason,
        upstream_status: int | None = None,
        *,
        usage: TokenUsage | None = None,
    ) -> None:
        if upstream_status is not None and not 100 <= upstream_status <= 599:
            raise ValueError("invalid upstream status")
        if usage is not None and not isinstance(usage, TokenUsage):
            raise ValueError("invalid usage")
        super().__init__(reason.value)
        self.reason = reason
        self.upstream_status = upstream_status
        self.usage = usage

    def with_usage(self, usage: TokenUsage) -> ProviderError:
        """The same failure with the token counts of the refused answer (unchanged if both
        counts are 0, which means: none reported)."""
        if usage.input_tokens <= 0 and usage.output_tokens <= 0:
            return self
        return ProviderError(self.reason, self.upstream_status, usage=usage)

    @property
    def timed_out(self) -> bool:
        """504 PROVIDER_TIMEOUT if true, else 502 PROVIDER_ERROR."""
        return self.reason in TIMEOUT_REASONS

    @property
    def dispatched(self) -> bool:
        """False only if the request has certainly not been sent."""
        return self.reason not in NOT_SENT_REASONS


@runtime_checkable
class ProviderPort(Protocol):
    """One configured provider. Implementations: demo (offline), OpenAI, Anthropic, Gemini.

    Preconditions: ``request`` contains only transformed, rechecked text; ``timeout_s`` is the
    total deadline for the call.
    Postconditions: returns a completely buffered, schema-checked answer or raises
    ``ProviderError``. Fixed endpoint per adapter, no redirects, no retries, no fallback; tool
    calls, several choices or non-text parts raise ``ProviderError(RESPONSE_UNSUPPORTED)``.
    Nothing of the request or the answer is logged.
    """

    @property
    def provider_id(self) -> str: ...

    def complete(self, request: CanonicalRequest, *, timeout_s: float) -> CanonicalResponse: ...


RouteKind = Literal["external", "local"]


@dataclass(frozen=True, slots=True)
class ModelRoute:
    """Public model alias (``/v1/models``) and where it goes. No endpoint, no secret."""

    alias: str
    provider_id: str
    provider_model: str
    display_name: str
    route_kind: RouteKind = "external"


@runtime_checkable
class ProviderRegistry(Protocol):
    """Resolves public model aliases to providers. Reads provider configs and secrets on every
    call so that changes in the control plane apply to the next request."""

    def routes(self) -> Sequence[ModelRoute]:
        """Usable routes only: provider enabled, key present, real providers allowed."""
        ...

    def resolve(self, alias: str) -> tuple[ModelRoute, ProviderPort] | None:
        """``None`` if the alias is unknown or currently not usable."""
        ...


DEMO_PROVIDER_ID: Final = "demo"
DEMO_MODEL_ALIAS: Final = "demo"
