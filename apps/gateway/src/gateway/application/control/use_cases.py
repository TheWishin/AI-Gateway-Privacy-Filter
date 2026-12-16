"""Control plane use cases (D1-10): policies, audit, usage, API keys, provider configs.

Rules for every use case here:

* Missing stores or a ``StoreError`` -> 503 (fail closed); nothing is skipped.
* Every mutation writes one admin event (actor, action, target id; no content) in the same
  transaction as the change (``admin_change``, INV-35, ADR-006). If the event cannot be written,
  nothing is stored, the call fails with 503 and no secret is handed out. A request that changes
  nothing (a repeated revocation, W1) writes no event (``AdminChange.unchanged``).
* Policy definitions contain custom terms: they are never logged and never echoed in errors;
  a ``PolicyError`` is mapped to reason and pointer only.
* Provider secrets are write-only: they go to ``services.secrets`` and are never returned.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import logging
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Final, Literal

from gw_privacy import policy as policy_engine

from gateway.application.services import Services
from gateway.domain.auth import Principal
from gateway.domain.stores import (
    DEMO_SERVICE_ACCOUNT_ID,
    AdapterType,
    ApiKeyRecord,
    AuditRecord,
    IssuedApiKey,
    PolicyStatus,
    ProviderConfigRecord,
    Rollback,
    StoredPolicy,
    StoreError,
    Stores,
    UsageDay,
)
from gateway.platform.config import REAL_PROVIDERS
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

logger = logging.getLogger("gateway.control")

#: Scopes of the demo administrator session (all of them; single admin in D1).
ADMIN_SCOPES: Final = (
    "chat:invoke",
    "models:read",
    "privacy:preview",
    "policy:read",
    "policy:write",
    "policy:approve",
    "audit:read",
    "usage:read",
    "service:manage",
    "keys:manage",
    "provider:manage",
)
ADMIN_ROLES: Final = ("tenant_owner", "policy_admin", "policy_approver", "auditor")
#: Scopes of the demo service account: data plane only (API-ABW-05).
SERVICE_ACCOUNT_SCOPES: Final = ("chat:invoke", "models:read", "privacy:preview")
DEMO_TENANT_SLUG: Final = "demo-org"
DEMO_SERVICE_ACCOUNT_CREATED_AT: Final = datetime(2026, 12, 15, tzinfo=UTC)

POLICY_SCAN_LIMIT: Final = 1000
AUDIT_DEFAULT_WINDOW: Final = timedelta(hours=24)
AUDIT_MAX_WINDOW: Final = timedelta(days=31)
USAGE_MAX_DAYS: Final = 366
_AUDIT_BATCH: Final = 200
#: ``to`` is exclusive; the default "now" must still include events written this instant.
_NOW_SLACK: Final = timedelta(seconds=1)
_AUDIT_MAX_ROUNDS: Final = 25
#: Placeholder id for validating a definition before the store assigns the real id.
_VALIDATION_POLICY_ID: Final = "00000000-0000-4000-8000-000000000000"

_PROVIDER_ADAPTERS: Final[Mapping[str, AdapterType]] = {
    "demo": "demo_offline",
    "openai": "openai_compatible_external",
    "anthropic": "anthropic",
    "gemini": "google_gemini",
}
_POLICY_REASONS: Final[Mapping[str, ErrorReason]] = {
    "PLATFORM_MINIMUM_VIOLATION": ErrorReason.PLATFORM_MINIMUM_VIOLATION,
    "UNKNOWN_FIELD": ErrorReason.UNKNOWN_FIELD,
    "DUPLICATE_KEY": ErrorReason.DUPLICATE_KEY,
    "LIMIT_EXCEEDED": ErrorReason.LIMIT_EXCEEDED,
}
#: Field names a policy error pointer may contain (schema_version 2); anything else is dropped.
_POINTER_FIELDS: Final = frozenset(
    {
        "schema_version",
        "mode",
        "route",
        "supported_languages",
        "unknown_language",
        "rules",
        "entity",
        "action",
        "threshold",
        "custom_terms",
        "uncertain",
        "unknown_content",
        "output_mode",
    }
)
_ACTION_RANK: Final[Mapping[str, int]] = {"allow": 0, "pseudonymize": 1, "redact": 2, "block": 3}


# --- Shared helpers -------------------------------------------------------------------------------


def unavailable() -> GatewayError:
    return GatewayError(ErrorCode.PRIVACY_UNAVAILABLE)


def not_found() -> GatewayError:
    return GatewayError(ErrorCode.NOT_FOUND)


def invalid(
    reason: ErrorReason = ErrorReason.INVALID_VALUE, param: str | None = None
) -> GatewayError:
    return GatewayError(
        ErrorCode.INVALID_REQUEST, reason=reason, details={"param": param} if param else None
    )


def require_stores(services: Services) -> Stores:
    if services.stores is None:
        raise unavailable()
    return services.stores


@contextlib.contextmanager
def store_guard() -> Iterator[None]:
    """Map ``StoreError`` to 503 without passing on anything from the store."""
    try:
        yield
    except StoreError:
        raise unavailable() from None


def as_utc(value: datetime) -> datetime:
    """Stores may hand back naive UTC timestamps; compare everything as aware UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def record_admin_event(
    stores: Stores,
    principal: Principal,
    *,
    request_id: str,
    event_type: str,
    resource_type: str,
    resource_id: str | None,
) -> None:
    """Admin event without content (D1-10 acceptance 4). Failure -> 503.

    A change records its event through ``AdminChange.record`` instead, so that both share one
    transaction; only the audited read (``audit.read``) calls this directly."""
    try:
        stores.audit.admin_event(
            request_id=request_id,
            actor_ref=principal.actor_ref,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
        )
    except StoreError:
        logger.error(
            "admin_event_failed", extra={"request_id": request_id, "event_type": event_type}
        )
        raise unavailable() from None


@dataclass(slots=True)
class AdminChange:
    """Stores bound to the transaction of one control plane change, and its admin event."""

    stores: Stores
    principal: Principal
    request_id: str
    recorded: bool = False
    #: Set by ``unchanged()``: the block ends without a change and without an event.
    no_change: bool = False

    def record(self, event_type: str, resource_type: str, resource_id: str | None) -> None:
        """Write the admin event of this change into its transaction. Failure -> 503."""
        if self.no_change:
            raise StoreError("ADMIN_CHANGE_CONFLICT")
        record_admin_event(
            self.stores,
            self.principal,
            request_id=self.request_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        self.recorded = True

    def unchanged(self) -> None:
        """End the block without a change and without an admin event, for a request that
        changes nothing, such as a repeated revocation (W1). Call it only after the store
        calls of the block reported that they changed nothing: the block is rolled back, so
        nothing it wrote is stored. If a store call of the block raised, even one whose
        exception the block handled, the block fails with 503 instead (``Rollback``). After
        ``record()`` it fails (503), and so does ``record()`` after it."""
        if self.recorded:
            raise StoreError("ADMIN_CHANGE_CONFLICT")
        self.no_change = True


@contextlib.contextmanager
def admin_change(stores: Stores, principal: Principal, *, request_id: str) -> Iterator[AdminChange]:
    """One transaction for a control plane change and its admin event (INV-35, ADR-006).

    Both commit together when the block ends. If the event, the change or the commit fails,
    nothing is stored and the call fails with 503; an exception of the block (404, 503) is
    passed on after the rollback. A block that recorded no event is not committed either; it
    fails with 503 unless it called ``unchanged()``, which rolls it back and ends it normally,
    provided that none of its store calls raised.
    """
    try:
        with stores.unit_of_work.atomic() as tx:
            change = AdminChange(tx, principal, request_id)
            yield change
            if change.no_change:
                raise Rollback  # stores nothing; StoreError if a store call of the block raised
            if not change.recorded:
                raise StoreError("ADMIN_EVENT_MISSING")
    except StoreError as exc:
        logger.error(
            "admin_change_failed", extra={"request_id": request_id, "error_type": exc.code}
        )
        raise unavailable() from None


# --- Policies -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PolicyView:
    policy: StoredPolicy
    active_policy_id: str | None
    relaxes_active_policy: bool | None


@dataclass(frozen=True, slots=True)
class PolicyActivationResult:
    policy: StoredPolicy
    active_from: datetime
    replaced_policy_id: str | None
    relaxation: bool


def policy_etag(policy: StoredPolicy, active_policy_id: str | None) -> str:
    """Strong ETag over the lifecycle state and the currently active policy (API-ABW-10)."""
    activated = policy.activated_at.isoformat() if policy.activated_at else "-"
    material = "|".join(
        (policy.policy_id, str(policy.version), policy.status, activated, active_policy_id or "-")
    )
    digest = hashlib.sha256(material.encode()).digest()[:24]
    return '"' + base64.urlsafe_b64encode(digest).decode("ascii") + '"'


def _safe_pointer(pointer: object) -> str | None:
    """Keep a JSON pointer only if it consists of known field names and indices."""
    if not isinstance(pointer, str) or not pointer.startswith("/") or len(pointer) > 100:
        return None
    for segment in pointer[1:].split("/"):
        is_index = segment.isascii() and segment.isdigit() and len(segment) <= 4
        if not (is_index or segment in _POINTER_FIELDS):
            return None
    return pointer


def validate_policy_definition(definition: Mapping[str, object], *, version: int) -> None:
    """Semantic validation through the policy engine (D1-04), called through its module.

    ``PolicyError`` -> 400 with reason and pointer only; an engine that is not available
    -> 503 (fail closed, the definition is not stored).
    """
    try:
        policy_engine.parse_policy(definition, policy_id=_VALIDATION_POLICY_ID, version=version)
    except policy_engine.PolicyError as exc:
        code = exc.code if isinstance(exc.code, str) else ""
        pointer = _safe_pointer(exc.pointer)
        raise invalid(
            _POLICY_REASONS.get(code, ErrorReason.INVALID_VALUE),
            "/definition" + pointer if pointer else None,
        ) from None
    except NotImplementedError:
        raise unavailable() from None


def _rules_of(definition: Mapping[str, object]) -> dict[str, tuple[int, float]] | None:
    rules = definition.get("rules")
    if not isinstance(rules, list):
        return None
    result: dict[str, tuple[int, float]] = {}
    for rule in rules:
        if not isinstance(rule, Mapping):
            return None
        entity, action, threshold = rule.get("entity"), rule.get("action"), rule.get("threshold")
        if (
            not isinstance(entity, str)
            or not isinstance(action, str)
            or action not in _ACTION_RANK
            or isinstance(threshold, bool)
            or not isinstance(threshold, int | float)
        ):
            return None
        result[entity] = (_ACTION_RANK[action], float(threshold))
    return result


def relaxes(candidate: Mapping[str, object], baseline: Mapping[str, object]) -> bool:
    """``True`` if ``candidate`` is weaker than ``baseline`` for any entity (weaker action or
    higher threshold) or drops a custom term. Unreadable definitions count as relaxation.
    A missing rule is not weaker: an entity without a rule is blocked (deny by default)."""
    new_rules, old_rules = _rules_of(candidate), _rules_of(baseline)
    new_terms, old_terms = candidate.get("custom_terms"), baseline.get("custom_terms")
    if new_rules is None or old_rules is None:
        return True
    if not isinstance(new_terms, list) or not isinstance(old_terms, list):
        return True
    for entity, (old_rank, old_threshold) in old_rules.items():
        if entity not in new_rules:
            continue
        new_rank, new_threshold = new_rules[entity]
        if new_rank < old_rank or new_threshold > old_threshold:
            return True
    return any(term not in new_terms for term in old_terms)


def list_policies(services: Services, *, status: PolicyStatus | None) -> list[StoredPolicy]:
    stores = require_stores(services)
    with store_guard():
        items = stores.policies.list(limit=POLICY_SCAN_LIMIT)
    return [item for item in items if status is None or item.status == status]


def _view(policy: StoredPolicy, active: StoredPolicy | None) -> PolicyView:
    compare = active is not None and active.policy_id != policy.policy_id
    return PolicyView(
        policy=policy,
        active_policy_id=active.policy_id if active else None,
        relaxes_active_policy=(
            relaxes(policy.definition, active.definition) if compare and active else None
        ),
    )


def get_policy(services: Services, policy_id: str) -> PolicyView:
    stores = require_stores(services)
    with store_guard():
        policy = stores.policies.get(policy_id)
        active = stores.policies.active()
    if policy is None:
        raise not_found()
    return _view(policy, active)


def create_policy(
    services: Services,
    principal: Principal,
    *,
    request_id: str,
    definition: Mapping[str, object],
) -> PolicyView:
    """Validate and store a new immutable version (``draft``); activation is separate."""
    stores = require_stores(services)
    with store_guard():
        latest = stores.policies.list(limit=1)
        active = stores.policies.active()
    validate_policy_definition(definition, version=latest[0].version + 1 if latest else 1)
    with admin_change(stores, principal, request_id=request_id) as change:
        created = change.stores.policies.create(definition, actor=principal.actor_ref)
        change.record("policy.created", "policy", created.policy_id)
    return _view(created, active)


def activate_policy(
    services: Services,
    principal: Principal,
    *,
    request_id: str,
    policy_id: str,
    if_match: str | None,
) -> PolicyActivationResult:
    """Activate a stored version. ``If-Match`` is checked when sent (412 on mismatch); D1 does
    not require it. The definition is validated again (platform minimum, INV-31)."""
    stores = require_stores(services)
    with store_guard():
        target = stores.policies.get(policy_id)
        active = stores.policies.active()
    if target is None:
        raise not_found()
    active_id = active.policy_id if active else None
    if if_match is not None and if_match != policy_etag(target, active_id):
        raise GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.INVALID_VALUE, status=412)
    validate_policy_definition(target.definition, version=target.version)
    relaxation = (
        active is not None
        and active.policy_id != target.policy_id
        and relaxes(target.definition, active.definition)
    )
    with admin_change(stores, principal, request_id=request_id) as change:
        try:
            activated = change.stores.policies.activate(policy_id, actor=principal.actor_ref)
        except KeyError:
            raise not_found() from None
        change.record("policy.activated", "policy", activated.policy_id)
    replaced = active_id if active_id is not None and active_id != activated.policy_id else None
    return PolicyActivationResult(
        policy=activated,
        active_from=activated.activated_at or services.clock(),
        replaced_policy_id=replaced,
        relaxation=relaxation,
    )


# --- Audit ----------------------------------------------------------------------------------------

AuditPosition = tuple[datetime, str]


@dataclass(frozen=True, slots=True)
class AuditQuery:
    stream: Literal["request", "admin"]
    start: datetime
    end: datetime
    limit: int
    decision: str | None = None
    route: str | None = None
    event_type: str | None = None
    request_id: str | None = None


def audit_window(
    services: Services, start: datetime | None, end: datetime | None
) -> tuple[datetime, datetime]:
    """``to`` defaults to now (inclusive), ``from`` to 24 h before ``to``; at most 31 days."""
    upper = as_utc(end) if end is not None else as_utc(services.clock()) + _NOW_SLACK
    lower = as_utc(start) if start is not None else upper - AUDIT_DEFAULT_WINDOW
    if lower >= upper:
        raise invalid()
    if upper - lower > AUDIT_MAX_WINDOW:
        raise invalid(ErrorReason.LIMIT_EXCEEDED)
    return lower, upper


def _matches(record: AuditRecord, query: AuditQuery) -> bool:
    return (
        (query.decision is None or (record.decision or "").lower() == query.decision)
        and (query.route is None or record.route == query.route)
        and (query.event_type is None or record.event_type == query.event_type)
        and (query.request_id is None or record.request_id == query.request_id)
    )


def list_audit_events(
    services: Services,
    principal: Principal,
    *,
    request_id: str,
    query: AuditQuery,
    after: AuditPosition | None,
) -> tuple[list[AuditRecord], AuditPosition | None]:
    """Newest first, filtered; the read itself is audited (``audit.read``)."""
    stores = require_stores(services)
    collected: list[AuditRecord] = []
    seen: set[str] = set()
    before = after[0] + timedelta(microseconds=1) if after else query.end
    exhausted = False
    last: AuditPosition | None = None
    for _ in range(_AUDIT_MAX_ROUNDS):
        with store_guard():
            batch = stores.audit.list(limit=_AUDIT_BATCH, before=before, stream=query.stream)
        fresh = [record for record in batch if record.event_id not in seen]
        if not fresh:
            exhausted = True
            break
        ordered = sorted(fresh, key=lambda r: (as_utc(r.occurred_at), r.event_id), reverse=True)
        for record in ordered:
            seen.add(record.event_id)
            position = (as_utc(record.occurred_at), record.event_id)
            if (after is not None and position >= after) or position[0] >= query.end:
                continue
            if position[0] < query.start:
                exhausted = True
                break
            last = position
            if _matches(record, query):
                collected.append(record)
        if exhausted or len(collected) > query.limit:
            break
        if len(batch) < _AUDIT_BATCH:
            exhausted = True
            break
        before = min(as_utc(record.occurred_at) for record in batch) + timedelta(microseconds=1)
    page = collected[: query.limit]
    if len(collected) > query.limit:
        next_position: AuditPosition | None = (as_utc(page[-1].occurred_at), page[-1].event_id)
    elif not exhausted and last is not None:
        next_position = last  # scan budget used up: let the client continue from here
    else:
        next_position = None
    record_admin_event(
        stores,
        principal,
        request_id=request_id,
        event_type="audit.read",
        resource_type="audit",
        resource_id=None,
    )
    return page, next_position


# --- Usage ----------------------------------------------------------------------------------------


def usage_report(
    services: Services, *, start: date, end: date, route: str | None
) -> list[UsageDay]:
    """Aggregates per day and route; no grouping by actor or key. At most 366 days."""
    if end < start:
        raise invalid()
    if (end - start).days + 1 > USAGE_MAX_DAYS:
        raise invalid(ErrorReason.LIMIT_EXCEEDED)
    stores = require_stores(services)
    with store_guard():
        rows = stores.usage.report(start=start, end=end)
    selected = [row for row in rows if route is None or row.route == route]
    return sorted(selected, key=lambda row: (row.day, row.route))


# --- Service accounts and API keys ----------------------------------------------------------------


def ensure_service_account(service_account_id: str) -> None:
    """D1 has exactly one pre-created service account; every other id is unknown."""
    if service_account_id != DEMO_SERVICE_ACCOUNT_ID:
        raise not_found()


def model_aliases(services: Services) -> list[str]:
    """Aliases currently usable (provider enabled, key present, real providers allowed)."""
    if services.providers is None:
        return []
    return sorted({route.alias for route in services.providers.routes()})


def list_api_keys(services: Services, service_account_id: str) -> list[ApiKeyRecord]:
    ensure_service_account(service_account_id)
    stores = require_stores(services)
    with store_guard():
        return list(stores.api_keys.list(service_account_id))


def issue_api_key(
    services: Services,
    principal: Principal,
    *,
    request_id: str,
    service_account_id: str,
    expires_in_days: int,
) -> IssuedApiKey:
    """Issue a key; the secret is returned exactly once by the caller and never stored.
    Without its admin event the key is not stored at all, and its secret is never shown."""
    ensure_service_account(service_account_id)
    stores = require_stores(services)
    with admin_change(stores, principal, request_id=request_id) as change:
        issued = change.stores.api_keys.issue(
            service_account_id, expires_in_days=expires_in_days, actor=principal.actor_ref
        )
        change.record("api_key.created", "api_key", issued.record.key_id)
    return issued


def revoke_api_key(
    services: Services, principal: Principal, *, request_id: str, key_id: str
) -> None:
    """Immediate and idempotent for known keys; unknown -> 404. Revoking a revoked key changes
    nothing and writes no second admin event; ``revoked_at`` keeps the first time (W1).
    Without its admin event the key stays valid and the call fails with 503 (INV-35; D1 has no
    revocation journal)."""
    stores = require_stores(services)
    with admin_change(stores, principal, request_id=request_id) as change:
        outcome = change.stores.api_keys.revoke_once(key_id, actor=principal.actor_ref)
        if outcome is None:
            raise not_found()
        if outcome == "already_revoked":
            change.unchanged()
        else:
            change.record("api_key.revoked", "api_key", key_id)


# --- Provider configs -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ProviderConfigCommand:
    name: str
    adapter_type: AdapterType
    endpoint_ref: str
    region_claim: str
    model: str | None
    enabled: bool
    #: Write-only provider key; goes to the secret store, never into a record or response.
    secret: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ProviderConfigView:
    record: ProviderConfigRecord
    secret_set: bool
    model_alias: str | None


def _views(services: Services, records: Sequence[ProviderConfigRecord]) -> list[ProviderConfigView]:
    routes = services.providers.routes() if services.providers is not None else ()
    aliases: dict[str, str] = {}
    for route in routes:
        aliases.setdefault(route.provider_id, route.alias)
    return [
        ProviderConfigView(
            record=record,
            secret_set=services.secrets.has(record.name),
            model_alias=aliases.get(record.name),
        )
        for record in records
    ]


def list_provider_configs(services: Services) -> list[ProviderConfigView]:
    stores = require_stores(services)
    with store_guard():
        records = list(stores.provider_configs.list())
    return _views(services, records)


def save_provider_config(
    services: Services,
    principal: Principal,
    *,
    request_id: str,
    command: ProviderConfigCommand,
) -> ProviderConfigView:
    """Create or update one of the four known providers (D1: upsert by name).

    Enabling a real provider needs ``GATEWAY_ALLOW_REAL_PROVIDERS=true`` (403
    ``REAL_PROVIDERS_DISABLED``). The demo provider takes no secret.
    """
    stores = require_stores(services)
    if _PROVIDER_ADAPTERS.get(command.name) != command.adapter_type:
        raise invalid(param="/adapter_type")
    is_real = command.name in REAL_PROVIDERS
    if not is_real and command.secret is not None:
        raise invalid(param="/secret")
    if is_real and command.enabled and not services.settings.allow_real_providers:
        raise GatewayError(ErrorCode.FORBIDDEN, reason=ErrorReason.REAL_PROVIDERS_DISABLED)
    with admin_change(stores, principal, request_id=request_id) as change:
        existing = change.stores.provider_configs.get(command.name)
        record = change.stores.provider_configs.upsert(
            name=command.name,
            adapter_type=command.adapter_type,
            endpoint_ref=command.endpoint_ref,
            region_claim=command.region_claim,
            status="approved" if command.enabled else "disabled",
            model=command.model,
            actor=principal.actor_ref,
        )
        change.record(
            "provider_config.updated" if existing else "provider_config.created",
            "provider_config",
            record.config_id,
        )
    # Only after the commit: a change that was rolled back leaves the secret store untouched.
    if command.secret is not None:
        services.secrets.set(command.name, command.secret)
    return _views(services, [record])[0]
