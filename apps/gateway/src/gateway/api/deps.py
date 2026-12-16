"""Authentication dependencies (ticket D1-10, owner: team A). Frozen signatures (D1-02).

* ``data_plane_principal``: ``Authorization: Bearer gwk_...`` (gateway API key) or the demo
  session cookie; with the session, every state-changing request (all POSTs, they carry raw
  text) also needs a valid ``X-CSRF-Token`` (ADR-010, INV-26). If an Authorization header is
  present, only the key counts: no fallback to the cookie. A request with both an
  Authorization header and the session cookie is refused with 401 (CK-03).
* ``admin_principal``: session only; gateway keys are refused with 403 (API-ABW-05).
* ``admin_mutation_principal``: session plus CSRF token.

Every CSRF check also applies Fetch Metadata and ``Origin`` (CS-05, ``check_request_origin``).

Tenant and actor come from server-side identity only. Tokens, cookies and keys never appear in
errors or logs.
"""

from __future__ import annotations

import hashlib
import re
from typing import Final

from starlette.requests import Request

from gateway.api.context import get_services
from gateway.application.control.sessions import AdminSession, is_well_formed_token
from gateway.application.control.use_cases import as_utc
from gateway.application.services import Services
from gateway.domain.auth import Principal
from gateway.domain.stores import StoreError
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError
from gateway.platform.hosts import is_request_origin, origin_allowed

#: Cookie name with ``Secure``; the ``__Host-`` prefix pins Path=/ and forbids Domain.
SECURE_SESSION_COOKIE: Final = "__Host-gw_session"
#: Cookie name without ``Secure`` (only allowed when bound to loopback, ADR-023 AB-2).
LOCAL_SESSION_COOKIE: Final = "gw_session"
CSRF_HEADER: Final = "x-csrf-token"
_SAFE_METHODS: Final = frozenset({"GET", "HEAD", "OPTIONS"})
_API_KEY_FORMAT: Final = re.compile(r"gwk_[a-z0-9]{8}_[A-Za-z0-9_-]{43}")
_SESSION_STATE: Final = "gw_admin_session"


def session_cookie_name(services: Services) -> str:
    return SECURE_SESSION_COOKIE if services.settings.cookie_secure else LOCAL_SESSION_COOKIE


def api_key_actor_ref(key_id: str) -> str:
    """Pseudonymous, stable actor ref of a gateway key (matches ``ActorRef``)."""
    return "act_key" + hashlib.sha256(f"actor-v1|{key_id}".encode()).hexdigest()[:24]


def current_session(request: Request) -> AdminSession | None:
    """Session resolved by a dependency of this request, if any."""
    session = getattr(request.state, _SESSION_STATE, None)
    return session if isinstance(session, AdminSession) else None


def _unauthenticated() -> GatewayError:
    return GatewayError(ErrorCode.UNAUTHENTICATED, headers={"WWW-Authenticate": "Bearer"})


def _csrf_failed() -> GatewayError:
    return GatewayError(ErrorCode.FORBIDDEN, reason=ErrorReason.CSRF_CHECK_FAILED)


def _api_key_principal(services: Services, authorization: str) -> Principal:
    scheme, _, token = authorization.strip().partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or _API_KEY_FORMAT.fullmatch(token) is None:
        raise _unauthenticated()
    if services.stores is None:
        raise GatewayError(ErrorCode.PRIVACY_UNAVAILABLE)
    now = services.clock()
    try:
        record = services.stores.api_keys.verify(token, now=now)
    except StoreError:
        raise GatewayError(ErrorCode.PRIVACY_UNAVAILABLE) from None
    # Defence in depth: never trust a revoked or expired record, whatever the store returned.
    if record is None or record.revoked_at is not None or as_utc(record.expires_at) <= as_utc(now):
        raise _unauthenticated()
    return Principal(
        kind="api_key", actor_ref=api_key_actor_ref(record.key_id), key_id=record.key_id
    )


def _session(request: Request, services: Services) -> AdminSession:
    session_id = request.cookies.get(session_cookie_name(services))
    if session_id is None or not is_well_formed_token(session_id):
        raise _unauthenticated()
    session = services.control.sessions.get(session_id, now=services.clock())
    if session is None:
        raise _unauthenticated()
    setattr(request.state, _SESSION_STATE, session)
    return session


def _is_request_origin(request: Request, origin: str) -> bool:
    hosts = request.headers.getlist("host")
    return len(hosts) == 1 and is_request_origin(origin, hosts[0], request.url.scheme)


def check_request_origin(request: Request, services: Services, *, required: bool) -> None:
    """Fetch Metadata and ``Origin`` (CS-05). ``Sec-Fetch-Site``, when sent, must be
    ``same-origin``. ``Origin``, when sent, is never ``null`` and must name an allowed host
    (http or https). With ``Sec-Fetch-Site: same-origin`` any port is enough (the Vite dev
    server proxies from its own port); without it ``Origin`` must be exactly the request's own
    origin: scheme, host and port of the ``Host`` header. With ``required`` (every cookie-based
    mutation) a request with neither header is refused as well; the login leaves it out
    because a client without a browser sends neither. Raises 403 ``CSRF_CHECK_FAILED``.
    Header values never appear in errors or logs."""
    fetch_site = request.headers.getlist("sec-fetch-site")
    origin = request.headers.getlist("origin")
    if len(fetch_site) > 1 or len(origin) > 1:
        raise _csrf_failed()
    if fetch_site and fetch_site[0] != "same-origin":
        raise _csrf_failed()
    if origin and not origin_allowed(origin[0], services.settings.allowed_hosts):
        raise _csrf_failed()
    if origin and not fetch_site and not _is_request_origin(request, origin[0]):
        raise _csrf_failed()
    if required and not fetch_site and not origin:
        raise _csrf_failed()


def _check_csrf(request: Request, services: Services, session: AdminSession) -> None:
    """Synchronizer token in ``X-CSRF-Token``: exactly one, constant-time compare (CS-04),
    after the Fetch Metadata and ``Origin`` check (CS-05)."""
    check_request_origin(request, services, required=True)
    presented = request.headers.getlist(CSRF_HEADER)
    if (
        len(presented) != 1
        or not is_well_formed_token(presented[0])
        or not session.csrf_matches(presented[0])
    ):
        raise _csrf_failed()


def _session_principal(session: AdminSession) -> Principal:
    return Principal(kind="session", actor_ref=session.actor_ref)


def _refuse_api_keys(request: Request) -> None:
    """Control plane: a gateway key is never accepted (403); any other credential in the
    Authorization header is not a valid credential here (401)."""
    for value in request.headers.getlist("authorization"):
        scheme, _, token = value.strip().partition(" ")
        if scheme.lower() == "bearer" and token.strip().startswith("gwk_"):
            raise GatewayError(ErrorCode.FORBIDDEN)
        raise _unauthenticated()


def data_plane_principal(request: Request) -> Principal:
    """Data plane: ``Authorization: Bearer <gateway key>`` or demo session cookie plus
    ``X-CSRF-Token`` (ADR-010). Raises 401 UNAUTHENTICATED or 403 FORBIDDEN (CSRF)."""
    services = get_services(request)
    authorization = request.headers.getlist("authorization")
    if authorization:
        # CK-03, OL-T24: a request with both credentials is refused, never resolved to one of
        # them (threat model 9.3). The web console sends the cookie only.
        if len(authorization) != 1 or session_cookie_name(services) in request.cookies:
            raise _unauthenticated()
        return _api_key_principal(services, authorization[0])
    session = _session(request, services)
    if request.method.upper() not in _SAFE_METHODS:
        _check_csrf(request, services, session)
    return _session_principal(session)


def admin_principal(request: Request) -> Principal:
    """Control plane reads: demo session cookie only; API keys are refused (API-ABW-05)."""
    services = get_services(request)
    _refuse_api_keys(request)
    return _session_principal(_session(request, services))


def admin_mutation_principal(request: Request) -> Principal:
    """Control plane mutations: session cookie plus valid ``X-CSRF-Token``."""
    services = get_services(request)
    _refuse_api_keys(request)
    session = _session(request, services)
    _check_csrf(request, services, session)
    return _session_principal(session)
