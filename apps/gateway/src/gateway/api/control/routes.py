"""Control plane routes (ticket D1-10). Frozen: module path and ``router`` name (D1-02).

D1-10 adds ``/api/v1/me``, policies, audit, usage, service accounts, keys and provider
configs; use cases live in ``gateway.application.control``.

Every route except ``/api/v1/me`` takes the demo admin session only (API-ABW-05); mutations
additionally need the CSRF token. Query strings are read strictly: unknown or repeated
parameters are rejected, values are never echoed.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Final, Literal, cast, get_args

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from gw_privacy.types import DataClass
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response

from gateway.api.context import get_request_id, get_services
from gateway.api.deps import (
    admin_mutation_principal,
    admin_principal,
    current_session,
    data_plane_principal,
)
from gateway.api.schemas.common import CategoryCounts
from gateway.api.schemas.control import (
    ApiKey,
    ApiKeyCreated,
    ApiKeyCreateRequest,
    ApiKeyList,
    AuditEvent,
    AuditEventList,
    AuditReason,
    DecisionCounts,
    Me,
    Membership,
    Policy,
    PolicyActivation,
    PolicyCreateRequest,
    PolicyDefinition,
    PolicyList,
    PolicySummary,
    ProviderConfig,
    ProviderConfigCreateRequest,
    ProviderConfigList,
    ServiceAccount,
    ServiceAccountList,
    UsageReport,
    UsageRow,
)
from gateway.application.control import use_cases
from gateway.application.control.cursor import CursorKey, CursorValue, keyset_page
from gateway.application.control.use_cases import (
    ADMIN_ROLES,
    ADMIN_SCOPES,
    DEMO_SERVICE_ACCOUNT_CREATED_AT,
    DEMO_TENANT_SLUG,
    SERVICE_ACCOUNT_SCOPES,
    AuditQuery,
    PolicyView,
    ProviderConfigCommand,
    ProviderConfigView,
    as_utc,
    invalid,
)
from gateway.application.services import Services
from gateway.domain.auth import Principal
from gateway.domain.stores import (
    DEMO_SERVICE_ACCOUNT_ID,
    DEMO_SERVICE_ACCOUNT_NAME,
    DEMO_TENANT_UUID,
    ApiKeyRecord,
    AuditRecord,
    StoredPolicy,
    UsageDay,
)
from gateway.platform.errors import ErrorReason
from gateway.platform.strict_json import CONTROL_PLANE_BODY_LIMIT, read_json_body
from gateway.platform.validation import validate_model

router = APIRouter()
logger = logging.getLogger("gateway.control")

AdminPrincipal = Annotated[Principal, Depends(admin_principal)]
AdminMutationPrincipal = Annotated[Principal, Depends(admin_mutation_principal)]
AnyPrincipal = Annotated[Principal, Depends(data_plane_principal)]

_UUID: Final = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_ALIAS: Final = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_EVENT_TYPE: Final = re.compile(r"[a-z_]{1,40}(\.[a-z_]{1,40}){1,3}")
_REQUEST_ID: Final = re.compile(r"req_[A-Za-z0-9]{1,40}")
_ACTOR_REF: Final = re.compile(r"act_[A-Za-z0-9]{8,40}")
_ETAG: Final = re.compile(r'"[A-Za-z0-9_-]{1,64}"')
_DAY: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DECISIONS: Final = ("allow", "pseudonymize", "redact", "block")
_DATA_CLASSES: Final = frozenset(member.value for member in DataClass)
_EPOCH: Final = datetime(1970, 1, 1, tzinfo=UTC)
#: Shown instead of a stored actor ref that does not match the contract format.
_UNKNOWN_ACTOR: Final = "act_unknown00"
_AUDIT_REASONS: Final = frozenset(get_args(AuditReason))


# --- Request helpers ------------------------------------------------------------------------------


class _Query:
    """Strict query string: unknown or repeated parameters -> 400; values are never echoed."""

    def __init__(self, request: Request, allowed: frozenset[str]) -> None:
        self._params = request.query_params
        for name in self._params:
            if name not in allowed:
                raise invalid(ErrorReason.UNKNOWN_FIELD)
            if len(self._params.getlist(name)) != 1:
                raise invalid()

    def raw(self, name: str) -> str:
        return self._params.get(name, "")

    def cursor(self) -> str | None:
        """Opaque cursor; format and signature are checked by the cursor codec."""
        return self._params.get("cursor")

    def text(self, name: str, pattern: re.Pattern[str]) -> str | None:
        value = self._params.get(name)
        if value is None:
            return None
        if pattern.fullmatch(value) is None:
            raise invalid()
        return value

    def choice(self, name: str, choices: Sequence[str]) -> str | None:
        value = self._params.get(name)
        if value is not None and value not in choices:
            raise invalid()
        return value

    def limit(self) -> int:
        value = self._params.get("limit")
        if value is None:
            return 50
        if not (value.isascii() and value.isdigit() and len(value) <= 3) or not (
            1 <= int(value) <= 100
        ):
            raise invalid()
        return int(value)

    def timestamp(self, name: str) -> datetime | None:
        value = self._params.get(name)
        if value is None:
            return None
        try:
            parsed = datetime.fromisoformat(value) if len(value) <= 40 else None
        except ValueError:
            parsed = None
        if parsed is None or parsed.tzinfo is None or "T" not in value:
            raise invalid()
        return parsed.astimezone(UTC)

    def day(self, name: str) -> date:
        value = self._params.get(name)
        if value is None or _DAY.fullmatch(value) is None:
            raise invalid()
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise invalid() from None


def _uuid(value: str) -> str:
    if _UUID.fullmatch(value) is None:
        raise invalid()
    return value


def _micros(value: datetime) -> int:
    return (as_utc(value) - _EPOCH) // timedelta(microseconds=1)


def _from_micros(value: int) -> datetime:
    try:
        return _EPOCH + timedelta(microseconds=value)
    except OverflowError:
        raise invalid() from None


def _after(
    services: Services, scope: str, cursor: str | None, types: Sequence[type]
) -> CursorKey | None:
    if cursor is None:
        return None
    return tuple(services.control.cursors.decode(scope, cursor, types=types))


def _next(services: Services, scope: str, position: Sequence[CursorValue] | None) -> str | None:
    return services.control.cursors.encode(scope, position) if position is not None else None


def _json(
    model: BaseModel, *, status: int = 200, headers: dict[str, str] | None = None
) -> JSONResponse:
    # No ``exclude_none``: the contract requires several properties that may be ``null``
    # (``next_cursor``, ``revoked_at``, ...). The schemas leave out ``Omittable`` fields without
    # a value instead, which covers every optional property that may not be ``null``.
    body = model.model_dump(mode="json", by_alias=True)
    return JSONResponse(body, status_code=status, headers=headers)


async def _body[M: BaseModel](request: Request, model: type[M]) -> M:
    return validate_model(model, await read_json_body(request, CONTROL_PLANE_BODY_LIMIT))


# --- Mapping to response schemas ------------------------------------------------------------------


def _ts(value: datetime | None) -> datetime | None:
    """Stores may return naive UTC timestamps; the API always emits an explicit offset."""
    return as_utc(value) if value is not None else None


def _actor(value: str) -> str:
    if _ACTOR_REF.fullmatch(value) is None:
        logger.warning("stored_actor_ref_invalid")
        return _UNKNOWN_ACTOR
    return value


def _reason(value: str | None) -> str | None:
    """Known reason codes only; anything else is dropped (closed list, never free text)."""
    if value is None or value in _AUDIT_REASONS:
        return value
    logger.warning("stored_audit_reason_invalid")
    return None


def _category_counts(counts: Mapping[str, int]) -> CategoryCounts | None:
    """Known data classes with a count above 0; anything else is dropped."""
    values = {
        str(key): value
        for key, value in counts.items()
        if str(key) in _DATA_CLASSES and isinstance(value, int) and not isinstance(value, bool)
    }
    return CategoryCounts.from_counts(values) if any(v > 0 for v in values.values()) else None


def _decision(value: str | None) -> str | None:
    lowered = value.lower() if value else None
    return lowered if lowered in _DECISIONS else None


def _policy_summary(policy: StoredPolicy) -> PolicySummary:
    return PolicySummary(
        id=policy.policy_id,
        version=policy.version,
        status=policy.status,
        route=policy.route,
        digest=policy.digest,
        created_at=as_utc(policy.created_at),
        created_by=_actor(policy.created_by),
        activated_at=_ts(policy.activated_at),
    )


def _policy(view: PolicyView) -> Policy:
    summary = _policy_summary(view.policy)
    return Policy(
        **summary.model_dump(),
        definition=PolicyDefinition.model_validate(dict(view.policy.definition)),
        relaxes_active_policy=view.relaxes_active_policy,
    )


def _audit_event(record: AuditRecord) -> AuditEvent:
    return AuditEvent.model_validate(
        {
            "id": record.event_id,
            "stream": record.stream,
            "event_type": record.event_type,
            "occurred_at": as_utc(record.occurred_at),
            "request_id": record.request_id,
            "actor_ref": _actor(record.actor_ref),
            "policy_version": record.policy_version,
            "decision": _decision(record.decision),
            "category_counts": _category_counts(record.category_counts),
            "route": record.route,
            "status": record.status,
            "error_code": record.error_code,
            "provider_dispatched": record.provider_dispatched,
            "latency_ms": record.latency_ms,
            "tokens_in": record.tokens_in,
            "tokens_out": record.tokens_out,
            "resource_type": record.resource_type,
            "resource_id": record.resource_id,
            "reason": _reason(record.reason),
        }
    )


def _usage_row(row: UsageDay) -> UsageRow:
    decisions = {
        str(key).lower(): value
        for key, value in row.decision_counts.items()
        if str(key).lower() in _DECISIONS and isinstance(value, int)
    }
    return UsageRow(
        day=row.day,
        route=row.route,
        requests=row.requests,
        tokens_in=row.tokens_in,
        tokens_out=row.tokens_out,
        decision_counts=DecisionCounts.model_validate(decisions) if decisions else None,
        category_counts=_category_counts(row.category_counts),
    )


def _api_key(record: ApiKeyRecord) -> ApiKey:
    return ApiKey(
        id=record.key_id,
        service_account_id=record.service_account_id,
        prefix=record.prefix,
        created_at=as_utc(record.created_at),
        expires_at=as_utc(record.expires_at),
        revoked_at=_ts(record.revoked_at),
    )


def _provider_config(view: ProviderConfigView) -> ProviderConfig:
    record = view.record
    return ProviderConfig.model_validate(
        {
            "id": record.config_id,
            "name": record.name,
            "adapter_type": record.adapter_type,
            "endpoint_ref": record.endpoint_ref,
            "region_claim": record.region_claim,
            "status": record.status,
            "approved_at": _ts(record.approved_at),
            "secret_set": view.secret_set,
            "created_at": as_utc(record.created_at),
            "model": record.model,
            "model_alias": view.model_alias,
        }
    )


# --- Identity -------------------------------------------------------------------------------------


@router.get("/api/v1/me")
def me(request: Request, principal: AnyPrincipal) -> JSONResponse:
    _Query(request, frozenset())
    if principal.kind == "session":
        session = current_session(request)
        body = Me(
            actor_type="user",
            memberships=[
                Membership(
                    tenant_id=DEMO_TENANT_UUID,
                    tenant_slug=DEMO_TENANT_SLUG,
                    roles=list(ADMIN_ROLES),
                    status="active",
                )
            ],
            active_tenant_id=DEMO_TENANT_UUID,
            permissions=list(ADMIN_SCOPES),
            csrf_token=session.csrf_token if session is not None else None,
        )
    else:
        body = Me(
            actor_type="service_account",
            memberships=[],
            active_tenant_id=DEMO_TENANT_UUID,
            permissions=list(SERVICE_ACCOUNT_SCOPES),
        )
    return _json(body)


# --- Policies -------------------------------------------------------------------------------------


@router.get("/api/v1/policies")
def list_policies(request: Request, principal: AdminPrincipal) -> JSONResponse:
    services = get_services(request)
    query = _Query(request, frozenset({"cursor", "limit", "status"}))
    status = query.choice("status", ("draft", "active", "superseded"))
    scope = f"policies|{query.raw('status')}"
    after = _after(services, scope, query.cursor(), (int, str))
    items = use_cases.list_policies(
        services, status=cast(Literal["draft", "active", "superseded"] | None, status)
    )
    page, next_key = keyset_page(
        items, lambda p: (p.version, p.policy_id), limit=query.limit(), after=after
    )
    body = PolicyList(
        data=[_policy_summary(p) for p in page], next_cursor=_next(services, scope, next_key)
    )
    return _json(body)


@router.post("/api/v1/policies", status_code=201)
async def create_policy(request: Request, principal: AdminMutationPrincipal) -> JSONResponse:
    services = get_services(request)
    payload = await _body(request, PolicyCreateRequest)
    view = await run_in_threadpool(
        use_cases.create_policy,
        services,
        principal,
        request_id=get_request_id(request),
        definition=payload.definition.model_dump(mode="json"),
    )
    headers = {
        "ETag": use_cases.policy_etag(view.policy, view.active_policy_id),
        "Location": f"/api/v1/policies/{view.policy.policy_id}",
    }
    return _json(_policy(view), status=201, headers=headers)


@router.get("/api/v1/policies/{policy_id}")
def get_policy(request: Request, policy_id: str, principal: AdminPrincipal) -> JSONResponse:
    services = get_services(request)
    _Query(request, frozenset())
    view = use_cases.get_policy(services, _uuid(policy_id))
    etag = use_cases.policy_etag(view.policy, view.active_policy_id)
    return _json(_policy(view), headers={"ETag": etag})


@router.post("/api/v1/policies/{policy_id}/activate")
def activate_policy(
    request: Request, policy_id: str, principal: AdminMutationPrincipal
) -> JSONResponse:
    services = get_services(request)
    _Query(request, frozenset())
    if_match = request.headers.get("if-match")
    if if_match is not None and _ETAG.fullmatch(if_match) is None:
        raise invalid()
    result = use_cases.activate_policy(
        services,
        principal,
        request_id=get_request_id(request),
        policy_id=_uuid(policy_id),
        if_match=if_match,
    )
    body = PolicyActivation(
        policy_id=result.policy.policy_id,
        version=result.policy.version,
        route=result.policy.route,
        active_from=as_utc(result.active_from),
        approved_by=principal.actor_ref,
        relaxation=result.relaxation,
        replaced_policy_id=result.replaced_policy_id,
    )
    etag = use_cases.policy_etag(result.policy, result.policy.policy_id)
    return _json(body, headers={"ETag": etag})


# --- Audit and usage ------------------------------------------------------------------------------


_AUDIT_PARAMS: Final = frozenset(
    {"cursor", "limit", "stream", "from", "to", "decision", "route", "event_type", "request_id"}
)


@router.get("/api/v1/audit/events")
def list_audit_events(request: Request, principal: AdminPrincipal) -> JSONResponse:
    services = get_services(request)
    query = _Query(request, _AUDIT_PARAMS)
    stream = query.choice("stream", ("request", "admin")) or "request"
    decision = query.choice("decision", _DECISIONS)
    route = query.text("route", _ALIAS)
    event_type = query.text("event_type", _EVENT_TYPE)
    request_id_filter = query.text("request_id", _REQUEST_ID)
    limit = query.limit()
    start, end = query.timestamp("from"), query.timestamp("to")
    # The cursor is bound to the filters (not to the page size).
    filters = sorted(_AUDIT_PARAMS - {"cursor", "limit"})
    scope = "audit|" + "|".join(query.raw(name) for name in filters)
    cursor = _after(services, scope, query.cursor(), (int, str, int))
    if cursor is not None:
        # Page 2 onwards keeps the window of page 1, even when ``from`` defaulted to "now".
        lower = _from_micros(cast(int, cursor[2]))
        after = (_from_micros(cast(int, cursor[0])), cast(str, cursor[1]))
        _, upper = use_cases.audit_window(services, start, end)
    else:
        lower, upper = use_cases.audit_window(services, start, end)
        after = None
    if lower >= upper:
        raise invalid()
    audit_query = AuditQuery(
        stream=cast(Literal["request", "admin"], stream),
        start=lower,
        end=upper,
        limit=limit,
        decision=decision,
        route=route,
        event_type=event_type,
        request_id=request_id_filter,
    )
    records, position = use_cases.list_audit_events(
        services,
        principal,
        request_id=get_request_id(request),
        query=audit_query,
        after=after,
    )
    next_cursor = _next(
        services,
        scope,
        (_micros(position[0]), position[1], _micros(lower)) if position is not None else None,
    )
    return _json(AuditEventList(data=[_audit_event(r) for r in records], next_cursor=next_cursor))


@router.get("/api/v1/usage")
def usage(request: Request, principal: AdminPrincipal) -> JSONResponse:
    services = get_services(request)
    query = _Query(request, frozenset({"from", "to", "route"}))
    start, end = query.day("from"), query.day("to")
    rows = use_cases.usage_report(services, start=start, end=end, route=query.text("route", _ALIAS))
    return _json(
        UsageReport.model_validate(
            {"from": start, "to": end, "data": [_usage_row(row) for row in rows]}
        )
    )


# --- Service accounts and keys --------------------------------------------------------------------


@router.get("/api/v1/service-accounts")
def list_service_accounts(request: Request, principal: AdminPrincipal) -> JSONResponse:
    services = get_services(request)
    query = _Query(request, frozenset({"cursor", "limit"}))
    account = ServiceAccount(
        id=DEMO_SERVICE_ACCOUNT_ID,
        name=DEMO_SERVICE_ACCOUNT_NAME,
        scopes=list(SERVICE_ACCOUNT_SCOPES),
        model_aliases=use_cases.model_aliases(services),
        status="active",
        created_at=DEMO_SERVICE_ACCOUNT_CREATED_AT,
    )
    scope = "service-accounts"
    after = _after(services, scope, query.cursor(), (int, str))
    page, next_key = keyset_page(
        [account], lambda a: (_micros(a.created_at), a.id), limit=query.limit(), after=after
    )
    return _json(ServiceAccountList(data=page, next_cursor=_next(services, scope, next_key)))


@router.get("/api/v1/service-accounts/{service_account_id}/keys")
def list_api_keys(
    request: Request, service_account_id: str, principal: AdminPrincipal
) -> JSONResponse:
    services = get_services(request)
    query = _Query(request, frozenset({"cursor", "limit"}))
    account_id = _uuid(service_account_id)
    scope = f"keys|{account_id}"
    after = _after(services, scope, query.cursor(), (int, str))
    records = use_cases.list_api_keys(services, account_id)
    page, next_key = keyset_page(
        records, lambda r: (_micros(r.created_at), r.key_id), limit=query.limit(), after=after
    )
    body = ApiKeyList(
        data=[_api_key(r) for r in page], next_cursor=_next(services, scope, next_key)
    )
    return _json(body)


@router.post("/api/v1/service-accounts/{service_account_id}/keys", status_code=201)
async def create_api_key(
    request: Request, service_account_id: str, principal: AdminMutationPrincipal
) -> JSONResponse:
    services = get_services(request)
    account_id = _uuid(service_account_id)
    payload = await _body(request, ApiKeyCreateRequest)
    issued = await run_in_threadpool(
        use_cases.issue_api_key,
        services,
        principal,
        request_id=get_request_id(request),
        service_account_id=account_id,
        expires_in_days=payload.expires_in_days,
    )
    body = ApiKeyCreated(**_api_key(issued.record).model_dump(), secret=issued.secret)
    return _json(body, status=201)


@router.delete("/api/v1/keys/{key_id}", status_code=204)
def revoke_api_key(request: Request, key_id: str, principal: AdminMutationPrincipal) -> Response:
    services = get_services(request)
    _Query(request, frozenset())
    use_cases.revoke_api_key(
        services, principal, request_id=get_request_id(request), key_id=_uuid(key_id)
    )
    return Response(status_code=204)


# --- Provider configs -----------------------------------------------------------------------------


@router.get("/api/v1/provider-configs")
def list_provider_configs(request: Request, principal: AdminPrincipal) -> JSONResponse:
    services = get_services(request)
    query = _Query(request, frozenset({"cursor", "limit"}))
    scope = "provider-configs"
    after = _after(services, scope, query.cursor(), (int, str))
    views = use_cases.list_provider_configs(services)
    page, next_key = keyset_page(
        views,
        lambda v: (_micros(v.record.created_at), v.record.config_id),
        limit=query.limit(),
        after=after,
    )
    body = ProviderConfigList(
        data=[_provider_config(v) for v in page], next_cursor=_next(services, scope, next_key)
    )
    return _json(body)


@router.post("/api/v1/provider-configs", status_code=201)
async def save_provider_config(request: Request, principal: AdminMutationPrincipal) -> JSONResponse:
    services = get_services(request)
    payload = await _body(request, ProviderConfigCreateRequest)
    command = ProviderConfigCommand(
        name=payload.name,
        adapter_type=payload.adapter_type,
        endpoint_ref=payload.endpoint_ref,
        region_claim=payload.region_claim,
        model=payload.model,
        enabled=payload.enabled,
        secret=payload.secret,
    )
    view = await run_in_threadpool(
        use_cases.save_provider_config,
        services,
        principal,
        request_id=get_request_id(request),
        command=command,
    )
    return _json(_provider_config(view), status=201)
