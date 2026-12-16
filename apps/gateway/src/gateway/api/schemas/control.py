"""Control plane schemas (Master v0.2 section 06, D1 cut of gateway-v1.yaml).

D1 deviations, all marked as proposals in gateway-d1.yaml: policy definition
``schema_version`` 2 (IP_ADDRESS, custom terms; ÄV-02), ``model`` on provider configs, login
routes and ``csrf_token`` on ``Me`` (ADR-010).

Response fields follow the contract on ``null``: optional properties that may not be ``null``
are ``Omittable`` and left out without a value; properties typed with ``null`` (``next_cursor``,
``revoked_at``, ``approved_at``, ...) are always sent.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, NonNegativeInt

from gateway.api.schemas.common import (
    ActorRef,
    CategoryCounts,
    ModelAlias,
    NextCursor,
    Omittable,
    PolicyVersionRef,
    PrivacyDecision,
    RequestId,
    ResponseModel,
    StrictModel,
    Uuid,
)

Scope = Literal[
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
]

# --- Session (proposal, ADR-010) -----------------------------------------------------------


class LoginRequest(StrictModel):
    #: No length bounds here: an empty or overlong password (more than 256 characters) is
    #: answered like a wrong one, with the generic 401 (``login.password_accepted``).
    password: str


class LoginResponse(ResponseModel):
    csrf_token: str


class Membership(ResponseModel):
    tenant_id: Uuid
    tenant_slug: str
    roles: list[Literal["tenant_owner", "policy_admin", "policy_approver", "auditor", "member"]]
    status: Literal["active", "suspended"]


class Me(ResponseModel):
    actor_type: Literal["user", "service_account"]
    memberships: Annotated[list[Membership], Field(max_length=50)]
    active_tenant_id: Uuid | None
    permissions: list[Scope]
    #: Proposal (ADR-010): CSRF token of the current session; absent for API keys.
    csrf_token: Omittable[str] = None


# --- Policies ------------------------------------------------------------------------------

PolicyEntity = Literal[
    "SECRET",
    "HIGH_RISK",
    "CH_AHV",
    "IBAN",
    "PAYMENT_CARD",
    "EMAIL",
    "PHONE",
    "ADDRESS",
    "IP_ADDRESS",
    "PERSON",
    "CONFIDENTIAL",
]
RouteName = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,63}$")]


class PolicyRule(StrictModel):
    entity: PolicyEntity
    action: PrivacyDecision
    threshold: Annotated[float, Field(ge=0, le=1, strict=False)]


class PolicyDefinition(StrictModel):
    """``schema_version`` 2 (ÄV-02). Platform minimum is checked by ``gw_privacy.policy``."""

    schema_version: Literal[2]
    mode: Literal["enforce"]
    route: RouteName
    supported_languages: Annotated[
        list[Literal["de", "en", "fr"]], Field(min_length=1, max_length=3)
    ]
    unknown_language: Literal["block"]
    rules: Annotated[list[PolicyRule], Field(min_length=1, max_length=64)]
    custom_terms: Annotated[
        list[Annotated[str, Field(min_length=2, max_length=64)]], Field(max_length=50)
    ]
    uncertain: Literal["block"]
    unknown_content: Literal["block"]
    output_mode: Literal["enforce"]


class PolicyCreateRequest(StrictModel):
    definition: PolicyDefinition


PolicyStatus = Literal["draft", "active", "superseded"]


class PolicySummary(ResponseModel):
    id: Uuid
    version: Annotated[int, Field(ge=1)]
    status: PolicyStatus
    route: RouteName
    digest: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    created_at: datetime
    created_by: ActorRef
    activated_at: datetime | None = None
    approved_by: ActorRef | None = None


class Policy(PolicySummary):
    definition: PolicyDefinition
    relaxes_active_policy: bool | None = None


class PolicyList(ResponseModel):
    data: Annotated[list[PolicySummary], Field(max_length=100)]
    next_cursor: NextCursor = None


class PolicyActivation(ResponseModel):
    policy_id: Uuid
    version: Annotated[int, Field(ge=1)]
    route: RouteName
    active_from: datetime
    approved_by: ActorRef
    relaxation: bool
    replaced_policy_id: Uuid | None = None


# --- Audit -----------------------------------------------------------------------------------

#: ``session.revoked``: ``replaced`` (new login in the same browser), ``logout``;
#: ``auth.login_failed``: failure class ``invalid_credentials``.
AuditReason = Literal["replaced", "logout", "invalid_credentials"]


class AuditEvent(ResponseModel):
    """Fields without a value are left out, never ``null`` (for example ``decision`` of an end
    event without a decision, ``provider_dispatched`` of a start event, request fields of admin
    events)."""

    id: Uuid
    stream: Literal["request", "admin"]
    event_type: Annotated[str, Field(pattern=r"^[a-z_]{1,40}(\.[a-z_]{1,40}){1,3}$")]
    occurred_at: datetime
    request_id: RequestId
    actor_ref: ActorRef
    policy_version: Omittable[PolicyVersionRef] = None
    decision: Omittable[PrivacyDecision] = None
    category_counts: Omittable[CategoryCounts] = None
    route: Omittable[ModelAlias] = None
    status: Omittable[Literal["started", "succeeded", "blocked", "failed"]] = None
    error_code: Omittable[str] = None
    provider_dispatched: Omittable[bool] = None
    latency_ms: Omittable[NonNegativeInt] = None
    tokens_in: Omittable[NonNegativeInt] = None
    tokens_out: Omittable[NonNegativeInt] = None
    resource_type: Omittable[str] = None
    resource_id: Omittable[str] = None
    #: Proposal (D1-10): closed code of session and login events, admin events only.
    reason: Omittable[AuditReason] = None


class AuditEventList(ResponseModel):
    data: Annotated[list[AuditEvent], Field(max_length=100)]
    next_cursor: NextCursor = None


# --- Usage -----------------------------------------------------------------------------------


class DecisionCounts(ResponseModel):
    allow: Omittable[NonNegativeInt] = None
    pseudonymize: Omittable[NonNegativeInt] = None
    redact: Omittable[NonNegativeInt] = None
    block: Omittable[NonNegativeInt] = None


class UsageRow(ResponseModel):
    day: date
    route: ModelAlias
    requests: NonNegativeInt
    tokens_in: Omittable[NonNegativeInt] = None
    tokens_out: Omittable[NonNegativeInt] = None
    decision_counts: Omittable[DecisionCounts] = None
    category_counts: Omittable[CategoryCounts] = None


class UsageReport(ResponseModel):
    from_: date = Field(alias="from", serialization_alias="from")
    to: date
    data: list[UsageRow]


# --- Service accounts and API keys ------------------------------------------------------------


class ServiceAccount(ResponseModel):
    id: Uuid
    name: str
    scopes: list[Scope]
    model_aliases: list[ModelAlias]
    status: Literal["active", "disabled"]
    created_at: datetime


class ServiceAccountList(ResponseModel):
    data: list[ServiceAccount]
    next_cursor: NextCursor = None


class ApiKey(ResponseModel):
    id: Uuid
    service_account_id: Uuid
    prefix: Annotated[str, Field(pattern=r"^gwk_[a-z0-9]{8}$")]
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None


class ApiKeyCreateRequest(StrictModel):
    expires_in_days: Annotated[int, Field(ge=1, le=365)]


class ApiKeyCreated(ApiKey):
    secret: Annotated[str, Field(pattern=r"^gwk_[a-z0-9]{8}_[A-Za-z0-9_-]{43}$")]


class ApiKeyList(ResponseModel):
    data: Annotated[list[ApiKey], Field(max_length=100)]
    next_cursor: NextCursor = None


# --- Provider configs (secret write-only) ------------------------------------------------------

AdapterType = Literal["demo_offline", "openai_compatible_external", "anthropic", "google_gemini"]
ProviderName = Literal["demo", "openai", "anthropic", "gemini"]
ProviderModelId = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")]


class ProviderConfig(ResponseModel):
    id: Uuid
    name: ProviderName
    adapter_type: AdapterType
    endpoint_ref: str
    region_claim: Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
    status: Literal["pending_review", "approved", "disabled"]
    approved_at: datetime | None = None
    secret_set: bool
    created_at: datetime
    #: D1 extension (proposed): provider model id used for this provider's alias.
    model: str | None = None
    #: D1 extension (proposed): public model alias served by this provider.
    model_alias: ModelAlias | None = None


class ProviderConfigCreateRequest(StrictModel):
    """D1: only the four known provider names; a real provider needs
    ``GATEWAY_ALLOW_REAL_PROVIDERS=true``. The secret lives in process memory only."""

    name: ProviderName
    adapter_type: AdapterType
    endpoint_ref: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")]
    region_claim: Annotated[str, Field(pattern=r"^[A-Z]{2}$")]
    secret: Annotated[str, Field(min_length=8, max_length=4096)] | None = None
    model: ProviderModelId | None = None
    enabled: bool = True


class ProviderConfigList(ResponseModel):
    data: Annotated[list[ProviderConfig], Field(max_length=100)]
    next_cursor: NextCursor = None


__all__ = [
    "AdapterType",
    "ApiKey",
    "ApiKeyCreateRequest",
    "ApiKeyCreated",
    "ApiKeyList",
    "AuditEvent",
    "AuditEventList",
    "AuditReason",
    "CategoryCounts",
    "DecisionCounts",
    "LoginRequest",
    "LoginResponse",
    "Me",
    "Membership",
    "Policy",
    "PolicyActivation",
    "PolicyCreateRequest",
    "PolicyDefinition",
    "PolicyList",
    "PolicyRule",
    "PolicySummary",
    "ProviderConfig",
    "ProviderConfigCreateRequest",
    "ProviderConfigList",
    "RequestId",
    "ServiceAccount",
    "ServiceAccountList",
    "UsageReport",
    "UsageRow",
]
