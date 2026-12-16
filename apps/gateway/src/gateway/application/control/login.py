"""Demo admin login (D1-10). Deliberate D1 deviation from section 02 and P01 (no OIDC), allowed
for the demo only (charter section 13).

The password comes from ``settings.admin_password`` only and is compared in constant time over
equal-length digests. Every well-formed attempt counts against a per-client and a global window
(the route refuses cross-site and non-JSON posts before, without counting them). Failures
produce one generic 401, also for an empty or an overlong password; neither the presented nor
the configured password ever appears in a response, log line, exception or audit event.

Audit events without content (ZU-08, catalogue: docs/design/observability/audit-ereignisse.md
section 10): ``session.created``, ``session.revoked`` (reason ``replaced`` or ``logout``) and
``auth.login_failed`` (failure class ``invalid_credentials``, actor ``ANONYMOUS_ACTOR``). They
never carry the session id, the CSRF token, the password, its length or the client address.
Throttled attempts and requests refused before counting write no event, so the audit log
cannot be flooded with them.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Final

from gateway.application.control.sessions import AdminSession
from gateway.application.services import Services
from gateway.domain.stores import ANONYMOUS_ACTOR, DEMO_ADMIN_ACTOR, StoreError
from gateway.platform.config import MAX_ADMIN_PASSWORD_LENGTH, Secret
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

logger = logging.getLogger("gateway.control.login")

#: Longest password the login accepts; a longer one is answered like a wrong one (401). The
#: start refuses a longer configured password (``load_settings``), so it can always log in.
PASSWORD_MAX_LENGTH: Final = MAX_ADMIN_PASSWORD_LENGTH
#: Resource type of the session and login events (no resource id: no session reference).
SESSION_RESOURCE: Final = "session"
#: Failure class of ``auth.login_failed``: wrong, empty or overlong password.
INVALID_CREDENTIALS: Final = "invalid_credentials"


def _digest(value: str) -> bytes:
    # ``surrogatepass``: lone surrogates from JSON escapes must not raise (and leak) here.
    return hashlib.sha256(value.encode("utf-8", "surrogatepass")).digest()


def password_matches(presented: str, expected: Secret) -> bool:
    return hmac.compare_digest(_digest(presented), _digest(expected.reveal()))


def password_accepted(presented: str, expected: Secret) -> bool:
    """Right password of an allowed length. An empty or overlong one is never right, and it is
    refused the same way as a wrong one (no separate answer, no separate log line)."""
    matches = password_matches(presented, expected)
    return 0 < len(presented) <= PASSWORD_MAX_LENGTH and matches


def rate_limited(retry_after_s: int) -> GatewayError:
    return GatewayError(
        ErrorCode.RATE_LIMITED,
        reason=ErrorReason.RATE_LIMIT,
        headers={"Retry-After": str(retry_after_s)},
    )


def unauthenticated() -> GatewayError:
    return GatewayError(ErrorCode.UNAUTHENTICATED, headers={"WWW-Authenticate": "Bearer"})


def unavailable() -> GatewayError:
    return GatewayError(ErrorCode.PRIVACY_UNAVAILABLE)


def throttle_login(services: Services, *, client: str, request_id: str) -> None:
    """Count one login attempt; 429 with ``Retry-After`` once a window is exhausted. A throttled
    attempt writes no audit event (log line only)."""
    state = services.control
    retry = state.login_per_client.hit(client)
    if retry is None:
        retry = state.login_global.hit("login")
    if retry is not None:
        logger.warning("admin_login_rate_limited", extra={"request_id": request_id})
        raise rate_limited(retry)


def _write_events(
    services: Services, *, request_id: str, events: tuple[tuple[str, str, str | None], ...]
) -> bool:
    """Write ``(event_type, actor_ref, reason)`` events in one transaction. ``False`` (logged
    without content) if the store is missing or the transaction fails: nothing is stored."""
    stores = services.stores
    try:
        if stores is None:
            raise StoreError("STORE_MISSING")
        with stores.unit_of_work.atomic() as tx:
            for event_type, actor_ref, reason in events:
                tx.audit.admin_event(
                    request_id=request_id,
                    actor_ref=actor_ref,
                    event_type=event_type,
                    resource_type=SESSION_RESOURCE,
                    resource_id=None,
                    reason=reason,
                )
    except StoreError as exc:
        for event_type, _, _ in events:
            logger.error(
                "admin_event_failed",
                extra={"request_id": request_id, "event_type": event_type, "error_type": exc.code},
            )
        return False
    return True


def login(
    services: Services, *, password: str, replaced_session_id: str | None, request_id: str
) -> AdminSession:
    """Check the password and open a new session. A session presented with the login request
    is revoked first, so every login yields a new id (session fixation).

    Audit: a refused password writes ``auth.login_failed`` and answers 401 even if that event
    cannot be written (logged). A successful login writes ``session.created``, and
    ``session.revoked`` with reason ``replaced`` for a valid presented session, in one
    transaction. If they cannot be written, the new session is revoked again and the call fails
    with 503 (fail closed, no cookie); the replaced session stays revoked (security first).
    """
    if not password_accepted(password, services.settings.admin_password):
        logger.warning("admin_login_failed", extra={"request_id": request_id})
        _write_events(
            services,
            request_id=request_id,
            events=(("auth.login_failed", ANONYMOUS_ACTOR, INVALID_CREDENTIALS),),
        )
        raise unauthenticated()
    sessions = services.control.sessions
    now = services.clock()
    events: tuple[tuple[str, str, str | None], ...] = ()
    if replaced_session_id is not None:
        replaced = sessions.get(replaced_session_id, now=now)
        if replaced is not None and sessions.revoke(replaced.session_id):
            events += (("session.revoked", replaced.actor_ref, "replaced"),)
    session = sessions.create(actor_ref=DEMO_ADMIN_ACTOR, now=now)
    events += (("session.created", session.actor_ref, None),)
    if not _write_events(services, request_id=request_id, events=events):
        sessions.revoke(session.session_id)
        logger.error("admin_login_refused_audit_failed", extra={"request_id": request_id})
        raise unavailable()
    logger.info("admin_login_succeeded", extra={"request_id": request_id})
    return session


def logout(services: Services, *, session: AdminSession, request_id: str) -> bool:
    """End ``session`` and write ``session.revoked`` with reason ``logout``. The session ends
    even if the event cannot be written (security first): ``False`` then, and the failure is
    logged; the caller still clears the cookie and answers 204."""
    revoked = services.control.sessions.revoke(session.session_id)
    logger.info("admin_logout", extra={"request_id": request_id})
    if not revoked:
        return True  # ended in between (expiry, a parallel logout): nothing left to record
    return _write_events(
        services,
        request_id=request_id,
        events=(("session.revoked", session.actor_ref, "logout"),),
    )
