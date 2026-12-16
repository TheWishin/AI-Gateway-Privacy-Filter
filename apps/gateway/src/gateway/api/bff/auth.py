"""Login and logout (ticket D1-10, proposal of ADR-010). Frozen: ``router`` name (D1-02).

``POST /api/v1/auth/login`` and ``POST /api/v1/auth/logout``.

Cookie: ``__Host-gw_session`` with ``Secure`` (``gw_session`` only when ``cookie_secure`` is off
on loopback), ``HttpOnly``, ``SameSite=Strict``, ``Path=/``, no ``Domain``, no ``Max-Age``
(the lifetime is enforced on the server). The CSRF token is returned in the body only.

Login throttling counts every well-formed attempt. A request that cannot be a login attempt of
the console is refused first and not counted: cross-site Fetch Metadata or a foreign ``Origin``
(403 ``CSRF_CHECK_FAILED``) and a body not declared as JSON (415). Otherwise any web page open
in the admin's browser could fill the admin's own window with simple cross-site posts.

A wrong, empty or overlong password gives the same generic 401 (counted); a missing field, a
wrong JSON type or invalid JSON gives 400 (counted too, the throttle runs before the body is
read). Audit events and their failure handling: ``gateway.application.control.login``. If the
event of a successful login cannot be written, the answer is 503 without a cookie. A logout
whose event cannot be written still ends the session, clears the cookie and answers 204.
"""

from __future__ import annotations

from typing import Annotated, Final

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response

from gateway.api.context import get_request_id, get_services
from gateway.api.deps import (
    admin_mutation_principal,
    check_request_origin,
    current_session,
    session_cookie_name,
)
from gateway.api.schemas.control import LoginRequest, LoginResponse
from gateway.application.control import login as login_use_case
from gateway.application.services import Services
from gateway.domain.auth import Principal
from gateway.platform.strict_json import read_json_body, require_json_content_type
from gateway.platform.validation import validate_model

router = APIRouter()

#: The login body holds one password; at most 256 characters are accepted (longer -> 401).
LOGIN_BODY_LIMIT: Final = 4 * 1024


def _client_key(request: Request) -> str:
    # Direct peer only: uvicorn runs without proxy headers, so this cannot be spoofed.
    return request.client.host if request.client is not None else "unknown"


def _set_session_cookie(response: Response, services: Services, session_id: str) -> None:
    response.set_cookie(
        session_cookie_name(services),
        session_id,
        path="/",
        secure=services.settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )


@router.post("/api/v1/auth/login")
async def login(request: Request) -> JSONResponse:
    services = get_services(request)
    request_id = get_request_id(request)
    # Cheap refusals from headers only, not counted (see the module docstring).
    check_request_origin(request, services, required=False)
    require_json_content_type(request)
    # Every well-formed attempt counts, before the body is even read.
    login_use_case.throttle_login(services, client=_client_key(request), request_id=request_id)
    body = validate_model(LoginRequest, await read_json_body(request, LOGIN_BODY_LIMIT))
    # The audit events go to the store: off the event loop, as in the other control routes.
    session = await run_in_threadpool(
        login_use_case.login,
        services,
        password=body.password,
        replaced_session_id=request.cookies.get(session_cookie_name(services)),
        request_id=request_id,
    )
    response = JSONResponse(LoginResponse(csrf_token=session.csrf_token).model_dump())
    _set_session_cookie(response, services, session.session_id)
    return response


@router.post("/api/v1/auth/logout", status_code=204)
def logout(
    request: Request, principal: Annotated[Principal, Depends(admin_mutation_principal)]
) -> Response:
    services = get_services(request)
    session = current_session(request)
    if session is not None:
        # Security first: the session ends and the cookie is cleared even if the audit event
        # cannot be written (the use case logs that failure).
        login_use_case.logout(services, session=session, request_id=get_request_id(request))
    response = Response(status_code=204)
    response.delete_cookie(
        session_cookie_name(services),
        path="/",
        secure=services.settings.cookie_secure,
        httponly=True,
        samesite="strict",
    )
    return response
