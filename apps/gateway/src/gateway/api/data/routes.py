"""Data plane routes (ticket D1-08). Frozen: module path and ``router`` name (D1-02).

``POST /v1/chat/completions``, ``GET /v1/models`` and ``POST /api/v1/privacy/preview``; use
cases live in ``gateway.application.data``. Order per request (INV-36): authentication
(dependency) -> rate limit (preview) -> body limit and strict JSON -> schema -> use case.
The blocking use cases run in the thread pool, never on the event loop.
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from typing import Annotated, Final

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from gw_privacy.types import Action
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

from gateway.api.context import get_request_id, get_services
from gateway.api.deps import data_plane_principal
from gateway.api.schemas.common import CategoryCounts, PrivacyDecision
from gateway.api.schemas.data import (
    AssistantMessage,
    ChatChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Model,
    ModelList,
    PrivacyPreviewRequest,
    PrivacyPreviewResponse,
    PrivacyStageResult,
    PrivacySummary,
    Usage,
)
from gateway.application.data.chat import ChatCommand, ChatInputMessage, ChatResult, complete_chat
from gateway.application.data.common import StageResult, privacy_headers
from gateway.application.data.errors import OutputBlockedError
from gateway.application.data.models import list_model_routes
from gateway.application.data.preview import preview_privacy
from gateway.domain.auth import Principal
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError
from gateway.platform.ratelimit import SlidingWindowLimiter
from gateway.platform.strict_json import DATA_PLANE_BODY_LIMIT, read_json_body
from gateway.platform.validation import validate_model

router = APIRouter()

PrincipalDep = Annotated[Principal, Depends(data_plane_principal)]

#: Preview limits per actor (docs/design/api/privacy-preview.md 6.1, assumption A-PV-07):
#: session 10 per minute, service account 60 per hour. Process-local (ADR-023 AB-9).
PREVIEW_LIMITS: Final[Mapping[str, tuple[int, float]]] = {
    "session": (10, 60.0),
    "api_key": (60, 3600.0),
}
_PREVIEW_LIMITERS_STATE: Final = "preview_limiters"
_LIMITER_LOCK = threading.Lock()
_MAX_MODELS: Final = 200
_DECISIONS: Final[Mapping[Action, PrivacyDecision]] = {
    Action.ALLOW: "allow",
    Action.PSEUDONYMIZE: "pseudonymize",
    Action.REDACT: "redact",
    Action.BLOCK: "block",
}


def _preview_limiter(request: Request, kind: str) -> SlidingWindowLimiter:
    """Process-local limiters, created once per app (tests may preset ``app.state``)."""
    state = request.app.state
    limiters: dict[str, SlidingWindowLimiter] | None = getattr(state, _PREVIEW_LIMITERS_STATE, None)
    if limiters is None:
        with _LIMITER_LOCK:
            limiters = getattr(state, _PREVIEW_LIMITERS_STATE, None)
            if limiters is None:
                limiters = {
                    name: SlidingWindowLimiter(limit, window)
                    for name, (limit, window) in PREVIEW_LIMITS.items()
                }
                setattr(state, _PREVIEW_LIMITERS_STATE, limiters)
    limiter = limiters.get(kind)
    if limiter is None:  # unknown principal kind: no unlimited fallback
        raise GatewayError(ErrorCode.FORBIDDEN)
    return limiter


def _enforce_preview_limit(request: Request, principal: Principal) -> None:
    """429 RATE_LIMITED with ``Retry-After`` (whole seconds) before the body is read."""
    retry_after = _preview_limiter(request, principal.kind).hit(
        f"{principal.kind}:{principal.actor_ref}"
    )
    if retry_after is not None:
        raise GatewayError(
            ErrorCode.RATE_LIMITED,
            reason=ErrorReason.RATE_LIMIT,
            headers={"Retry-After": str(retry_after)},
        )


def _require_last_user_message(body: ChatCompletionRequest) -> None:
    """Semantic rule beyond the schema (gateway-d1.yaml, API-ABW-15)."""
    if body.messages[-1].role != "user":
        raise GatewayError(
            ErrorCode.INVALID_REQUEST,
            reason=ErrorReason.INVALID_VALUE,
            details={"param": "/messages"},
        )


def _stage(stage: StageResult) -> PrivacyStageResult:
    return PrivacyStageResult(
        decision=_DECISIONS[stage.decision],
        category_counts=CategoryCounts.from_counts(dict(stage.category_counts)),
    )


def _chat_response(result: ChatResult) -> ChatCompletionResponse:
    usage = None
    if result.usage is not None:
        usage = Usage(
            prompt_tokens=result.usage.input_tokens,
            completion_tokens=result.usage.output_tokens,
            total_tokens=result.usage.input_tokens + result.usage.output_tokens,
        )
    return ChatCompletionResponse(
        id=result.request_id,
        created=result.created,
        model=result.model,
        choices=[
            ChatChoice(
                message=AssistantMessage(content=result.text),
                finish_reason=result.finish_reason,
            )
        ],
        usage=usage,
        privacy=PrivacySummary(
            decision=_DECISIONS[result.decision],
            input=_stage(result.input),
            output=_stage(result.output),
        ),
    )


def _render_chat(result: ChatResult) -> JSONResponse:
    """Called by the use case before usage and audit finish; a failure here withholds the
    answer and is audited as failed."""
    return JSONResponse(
        _chat_response(result).model_dump(mode="json", exclude_none=True),
        headers=privacy_headers(version_ref=result.policy_version, decision=result.decision),
    )


def _output_blocked_response(request_id: str, error: OutputBlockedError) -> JSONResponse:
    """Error envelope with the output-stage catalogue text (ÄV-FK-02)."""
    body: dict[str, object] = {
        "code": error.code.value,
        "message": error.message,
        "request_id": request_id,
    }
    details = error.body_details()
    if details:
        body["details"] = details
    headers = {"x-should-retry": "false", **error.headers}
    return JSONResponse({"error": body}, status_code=error.status, headers=headers)


@router.post("/v1/chat/completions")
async def create_chat_completion(request: Request, principal: PrincipalDep) -> JSONResponse:
    services = get_services(request)
    request_id = get_request_id(request)
    body = validate_model(
        ChatCompletionRequest, await read_json_body(request, DATA_PLANE_BODY_LIMIT)
    )
    _require_last_user_message(body)
    command = ChatCommand(
        model=body.model,
        messages=tuple(
            ChatInputMessage(role=message.role, content=message.content)
            for message in body.messages
        ),
        max_tokens=body.max_tokens,
    )
    try:
        return await run_in_threadpool(
            complete_chat, services, principal, request_id, command, _render_chat
        )
    except OutputBlockedError as error:
        return _output_blocked_response(request_id, error)


@router.get("/v1/models")
async def list_models(request: Request, principal: PrincipalDep) -> JSONResponse:
    services = get_services(request)
    request_id = get_request_id(request)
    routes = await run_in_threadpool(list_model_routes, services, request_id)
    created = max(0, int(services.clock().timestamp()))
    data: list[Model] = []
    for route in routes:
        try:
            data.append(Model(id=route.alias, created=created, route_kind=route.route_kind))
        except ValidationError:
            continue  # alias outside the public pattern: not offered
        if len(data) >= _MAX_MODELS:
            break
    return JSONResponse(ModelList(data=data).model_dump(mode="json", exclude_none=True))


@router.post("/api/v1/privacy/preview")
async def preview(request: Request, principal: PrincipalDep) -> JSONResponse:
    services = get_services(request)
    request_id = get_request_id(request)
    _enforce_preview_limit(request, principal)
    body = validate_model(
        PrivacyPreviewRequest, await read_json_body(request, DATA_PLANE_BODY_LIMIT)
    )
    result = await run_in_threadpool(preview_privacy, services, request_id, body.model, body.text)
    try:
        response = PrivacyPreviewResponse(
            decision=_DECISIONS[result.decision],
            category_counts=CategoryCounts.from_counts(dict(result.category_counts)),
            transformed_text=result.transformed_text,
            detector=result.detector or None,
        )
    except ValidationError:
        raise GatewayError(
            ErrorCode.PRIVACY_UNAVAILABLE, details={"provider_dispatched": False}
        ) from None
    return JSONResponse(
        response.model_dump(mode="json", exclude_none=True),
        headers=privacy_headers(version_ref=result.policy_version, decision=result.decision),
    )
