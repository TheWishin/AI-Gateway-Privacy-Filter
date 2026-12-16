"""Demo admin login (D1-10). Deliberate D1 deviation from section 02 and P01 (no OIDC), allowed
for the demo only (charter section 13).

The password comes from ``settings.admin_password`` only and is compared in constant time over
equal-length digests. Every well-formed attempt counts against a per-client and a global window
(the route refuses cross-site and non-JSON posts before, without counting them). Failures
produce one generic 401; neither the presented nor the configured password ever appears in a
response, log line or exception.
"""

from __future__ import annotations

import hashlib
import hmac
import logging

from gateway.application.control.sessions import AdminSession
from gateway.application.services import Services
from gateway.domain.stores import DEMO_ADMIN_ACTOR
from gateway.platform.config import Secret
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

logger = logging.getLogger("gateway.control.login")


def _digest(value: str) -> bytes:
    # ``surrogatepass``: lone surrogates from JSON escapes must not raise (and leak) here.
    return hashlib.sha256(value.encode("utf-8", "surrogatepass")).digest()


def password_matches(presented: str, expected: Secret) -> bool:
    return hmac.compare_digest(_digest(presented), _digest(expected.reveal()))


def rate_limited(retry_after_s: int) -> GatewayError:
    return GatewayError(
        ErrorCode.RATE_LIMITED,
        reason=ErrorReason.RATE_LIMIT,
        headers={"Retry-After": str(retry_after_s)},
    )


def unauthenticated() -> GatewayError:
    return GatewayError(ErrorCode.UNAUTHENTICATED, headers={"WWW-Authenticate": "Bearer"})


def throttle_login(services: Services, *, client: str, request_id: str) -> None:
    """Count one login attempt; 429 with ``Retry-After`` once a window is exhausted."""
    state = services.control
    retry = state.login_per_client.hit(client)
    if retry is None:
        retry = state.login_global.hit("login")
    if retry is not None:
        logger.warning("admin_login_rate_limited", extra={"request_id": request_id})
        raise rate_limited(retry)


def login(
    services: Services, *, password: str, replaced_session_id: str | None, request_id: str
) -> AdminSession:
    """Check the password and open a new session. A session presented with the login request
    is revoked first, so every login yields a new id (session fixation)."""
    if not password_matches(password, services.settings.admin_password):
        logger.warning("admin_login_failed", extra={"request_id": request_id})
        raise unauthenticated()
    sessions = services.control.sessions
    if replaced_session_id is not None:
        sessions.revoke(replaced_session_id)
    session = sessions.create(actor_ref=DEMO_ADMIN_ACTOR, now=services.clock())
    logger.info("admin_login_succeeded", extra={"request_id": request_id})
    return session


def logout(services: Services, *, session_id: str, request_id: str) -> None:
    services.control.sessions.revoke(session_id)
    logger.info("admin_logout", extra={"request_id": request_id})
