"""Store ports and records (interface I-5, frozen with D1-02).

Records hold metadata only: no prompt, answer, finding text or hash of them (INV-13 to INV-15).
D1 implementation: SQLite (ADR-023 AB-1), single tenant ``t_demo``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Final, Literal, Protocol

DEMO_TENANT_ID: Final = "t_demo"
#: Stable tenant UUID exposed by ``/api/v1/me`` (single tenant in D1).
DEMO_TENANT_UUID: Final = "00000000-0000-4000-8000-000000000001"
DEMO_ADMIN_ACTOR: Final = "act_demoadmin01"
#: Actor of an event without a known identity (failed login, ZU-08): a fixed placeholder that
#: stands for nobody, never derived from the request.
ANONYMOUS_ACTOR: Final = "act_anonymous"
#: Pre-created demo service account (UUID) for API keys.
DEMO_SERVICE_ACCOUNT_ID: Final = "00000000-0000-4000-8000-0000000000a1"
DEMO_SERVICE_ACCOUNT_NAME: Final = "demo-client"


class StoreError(Exception):
    """Persistence failed. Carries a stable code only. Callers fail closed."""

    def __init__(self, code: str = "STORE_FAILED") -> None:
        super().__init__(code)
        self.code = code


# --- Policies -------------------------------------------------------------------------------

PolicyStatus = Literal["draft", "active", "superseded"]


@dataclass(frozen=True, slots=True)
class StoredPolicy:
    policy_id: str  # UUID
    version: int
    status: PolicyStatus
    route: str
    digest: str  # sha256 hex of the canonical definition
    created_at: datetime
    created_by: str  # actor ref
    activated_at: datetime | None
    #: Validated definition (schema_version 2). Contains custom terms: never log it.
    definition: Mapping[str, object] = field(repr=False)


class PolicyStore(Protocol):
    def active(self) -> StoredPolicy | None: ...

    def get(self, policy_id: str) -> StoredPolicy | None: ...

    def list(self, *, limit: int = 50) -> Sequence[StoredPolicy]:
        """Newest version first."""
        ...

    def create(self, definition: Mapping[str, object], *, actor: str) -> StoredPolicy:
        """Store a new immutable version (status ``draft``). The caller validated it."""
        ...

    def activate(self, policy_id: str, *, actor: str) -> StoredPolicy:
        """Make ``policy_id`` the only active version; the previous one becomes superseded.
        Raises ``KeyError`` if unknown."""
        ...


# --- Audit (request events, metadata only, Master v0.2 section 04 allowlist) ----------------

RequestStatus = Literal["started", "succeeded", "blocked", "failed"]
EndpointKind = Literal["chat", "preview"]


@dataclass(frozen=True, slots=True)
class RequestEventStart:
    request_id: str
    occurred_at: datetime
    endpoint: EndpointKind
    actor_ref: str
    route: str | None  # model alias
    provider_id: str | None
    policy_id: str | None
    policy_version: int | None
    decision: str | None  # lower-case PrivacyDecision
    category_counts: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RequestEventEnd:
    request_id: str
    occurred_at: datetime
    status: RequestStatus
    error_code: str | None = None
    provider_dispatched: bool = False
    output_decision: str | None = None
    output_category_counts: Mapping[str, int] = field(default_factory=dict)
    latency_ms: int | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None


@dataclass(frozen=True, slots=True)
class AuditRecord:
    """One row of the audit list (request or admin stream)."""

    event_id: str
    stream: Literal["request", "admin"]
    event_type: str  # e.g. ``request.started``, ``request.succeeded``, ``policy.activated``
    occurred_at: datetime
    request_id: str
    actor_ref: str
    route: str | None = None
    policy_version: str | None = None
    decision: str | None = None
    category_counts: Mapping[str, int] = field(default_factory=dict)
    status: RequestStatus | None = None
    error_code: str | None = None
    provider_dispatched: bool | None = None
    latency_ms: int | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    #: Admin events only: closed code from the audit catalogue, never free text
    #: (``session.revoked``: ``replaced``, ``logout``; ``auth.login_failed``:
    #: ``invalid_credentials``).
    reason: str | None = None


class AuditStore(Protocol):
    def start(self, event: RequestEventStart) -> None:
        """Must raise ``StoreError`` if the event is not durably written (INV-33)."""
        ...

    def finish(self, event: RequestEventEnd) -> None:
        """Must raise ``StoreError`` if not written; the caller then withholds the answer."""
        ...

    def admin_event(
        self,
        *,
        request_id: str,
        actor_ref: str,
        event_type: str,
        resource_type: str,
        resource_id: str | None,
        reason: str | None = None,
    ) -> None:
        """Record a control plane mutation without content (D1-10 acceptance 4). Write it through
        the stores of ``UnitOfWork.atomic()``, together with the change it records (INV-35).
        ``reason``: closed code of the catalogue (see ``AuditRecord.reason``), never free text."""
        ...

    def list(
        self,
        *,
        limit: int = 50,
        before: datetime | None = None,
        stream: Literal["request", "admin"] | None = None,
    ) -> Sequence[AuditRecord]:
        """Newest first."""
        ...


# --- API keys --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ApiKeyRecord:
    key_id: str  # UUID
    service_account_id: str
    prefix: str  # ``gwk_`` + 8 lower-case alphanumerics, public
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class IssuedApiKey:
    record: ApiKeyRecord
    #: Full secret, returned exactly once and never stored (only its HMAC digest).
    secret: str = field(repr=False)


#: What ``ApiKeyStore.revoke_once`` did: revoked the key now, or nothing because it was revoked
#: before (``revoked_at`` keeps the first time).
RevokeOutcome = Literal["revoked", "already_revoked"]


class ApiKeyStore(Protocol):
    def issue(self, service_account_id: str, *, expires_in_days: int, actor: str) -> IssuedApiKey:
        """At least 256 bits of randomness; store prefix and HMAC-SHA256(pepper, secret)."""
        ...

    def verify(self, presented: str, *, now: datetime) -> ApiKeyRecord | None:
        """Constant-time comparison; ``None`` for unknown, revoked or expired keys."""
        ...

    def revoke(self, key_id: str, *, actor: str) -> bool:
        """Effective immediately. ``False`` if unknown."""
        ...

    def revoke_once(self, key_id: str, *, actor: str) -> RevokeOutcome | None:
        """``revoke`` that reports whether this call changed the key: ``already_revoked`` if
        it was revoked before (nothing is written), ``None`` if unknown."""
        ...

    def list(self, service_account_id: str) -> Sequence[ApiKeyRecord]: ...


# --- Provider configs (never secrets) ------------------------------------------------------

AdapterType = Literal["demo_offline", "openai_compatible_external", "anthropic", "google_gemini"]


@dataclass(frozen=True, slots=True)
class ProviderConfigRecord:
    config_id: str  # UUID
    name: str  # ``demo``, ``openai``, ``anthropic``, ``gemini``
    adapter_type: AdapterType
    endpoint_ref: str
    region_claim: str
    status: Literal["pending_review", "approved", "disabled"]
    model: str | None
    created_at: datetime
    approved_at: datetime | None = None


class ProviderConfigStore(Protocol):
    def list(self) -> Sequence[ProviderConfigRecord]: ...

    def get(self, name: str) -> ProviderConfigRecord | None: ...

    def upsert(
        self,
        *,
        name: str,
        adapter_type: AdapterType,
        endpoint_ref: str,
        region_claim: str,
        status: Literal["pending_review", "approved", "disabled"],
        model: str | None,
        actor: str,
    ) -> ProviderConfigRecord: ...


# --- Usage ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class UsageDay:
    day: date
    route: str
    requests: int
    tokens_in: int
    tokens_out: int
    decision_counts: Mapping[str, int]
    category_counts: Mapping[str, int]


class UsageStore(Protocol):
    def record(
        self,
        *,
        day: date,
        route: str,
        decision: str,
        category_counts: Mapping[str, int],
        tokens_in: int,
        tokens_out: int,
    ) -> None: ...

    def report(self, *, start: date, end: date) -> Sequence[UsageDay]: ...


# --- Provider secrets (process memory only, ADR-023 AB-4) ------------------------------------


class ProviderSecretStore(Protocol):
    def set(self, provider_id: str, secret: str) -> None: ...

    def get(self, provider_id: str) -> str | None: ...

    def has(self, provider_id: str) -> bool: ...

    def clear(self, provider_id: str) -> None: ...


# --- Unit of work (INV-35, ADR-006) ------------------------------------------------------------


class Rollback(Exception):
    """Raised inside ``UnitOfWork.atomic()`` to end a block that changed nothing: the block is
    rolled back and ends without an exception, unless a store call of the block raised before
    (then ``StoreError``, see ``UnitOfWork.atomic``)."""


class UnitOfWork(Protocol):
    def atomic(self) -> AbstractContextManager[Stores]:
        """Open one transaction over all stores and yield stores bound to it.

        Writes through the yielded stores commit together when the block ends without an
        exception and are all rolled back when it raises, so a control plane change and its
        admin event are stored together or not at all. Raises ``StoreError`` if the transaction
        cannot be opened, was lost or cannot be committed; nothing of the block is stored then.
        A store call that raises may already have written part of its change: let its
        exception end the block instead of going on (an implementation may refuse to commit a
        block that went on). A block that raises ``Rollback`` stores nothing and ends without
        an exception, but only if none of its store calls raised, not even one whose exception
        the block handled: otherwise ``atomic()`` raises ``StoreError``, so that a failure
        never ends as "nothing changed". Writes through other store objects are not part of the
        transaction. Inside a block, such a write can wait for the block's own write lock and
        then fail. The yielded stores are unusable after the block, and units of work do not
        nest.
        """
        ...


@dataclass(frozen=True, slots=True)
class Stores:
    policies: PolicyStore
    audit: AuditStore
    api_keys: ApiKeyStore
    provider_configs: ProviderConfigStore
    usage: UsageStore
    unit_of_work: UnitOfWork

    def ping(self) -> bool:
        """Cheap readiness check used by ``/health/ready``."""
        try:
            self.policies.active()
        except Exception:  # noqa: BLE001 - readiness must never raise
            return False
        return True
