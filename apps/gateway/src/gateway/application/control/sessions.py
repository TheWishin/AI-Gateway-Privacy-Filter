"""In-memory demo admin sessions (D1-10, ADR-010; design: oidc-anmeldung-pkce-und-csrf.md ZU-04).

Process memory only, never persisted. Session ids and CSRF tokens carry 256 bits of randomness;
the store keys sessions by the SHA-256 digest of the id, so the id itself is not kept. Neither
the id nor the CSRF token ever appears in ``repr``, logs or exceptions.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Final

IDLE_TIMEOUT: Final = timedelta(minutes=30)
ABSOLUTE_LIFETIME: Final = timedelta(hours=8)
MAX_SESSIONS: Final = 1000
#: 32 random bytes, base64url without padding (CK-02).
_TOKEN_FORMAT: Final = re.compile(r"[A-Za-z0-9_-]{43}")


def is_well_formed_token(value: str) -> bool:
    """Format check for session ids and CSRF tokens before any lookup or comparison."""
    return _TOKEN_FORMAT.fullmatch(value) is not None


def _digest(session_id: str) -> str:
    return hashlib.sha256(session_id.encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True)
class AdminSession:
    """One demo admin session. ``session_id`` and ``csrf_token`` are secrets."""

    session_id: str = field(repr=False)
    csrf_token: str = field(repr=False)
    actor_ref: str
    created_at: datetime
    last_seen_at: datetime

    def csrf_matches(self, presented: str) -> bool:
        """Constant-time comparison of a presented CSRF token."""
        return hmac.compare_digest(
            presented.encode("utf-8", "surrogatepass"), self.csrf_token.encode("ascii")
        )


class SessionStore:
    """Thread-safe session store with idle timeout and absolute lifetime."""

    def __init__(
        self,
        *,
        idle_timeout: timedelta = IDLE_TIMEOUT,
        absolute_lifetime: timedelta = ABSOLUTE_LIFETIME,
        max_sessions: int = MAX_SESSIONS,
    ) -> None:
        if idle_timeout <= timedelta(0) or absolute_lifetime <= timedelta(0) or max_sessions < 1:
            raise ValueError("invalid session settings")
        self._idle = idle_timeout
        self._absolute = absolute_lifetime
        self._max = max_sessions
        self._sessions: dict[str, AdminSession] = {}
        self._lock = threading.Lock()

    def create(self, *, actor_ref: str, now: datetime) -> AdminSession:
        """New session with a fresh id and CSRF token (never reuses an id)."""
        session = AdminSession(
            session_id=secrets.token_urlsafe(32),
            csrf_token=secrets.token_urlsafe(32),
            actor_ref=actor_ref,
            created_at=now,
            last_seen_at=now,
        )
        with self._lock:
            self._purge_expired(now)
            if len(self._sessions) >= self._max:
                oldest = min(self._sessions, key=lambda key: self._sessions[key].last_seen_at)
                del self._sessions[oldest]
            self._sessions[_digest(session.session_id)] = session
        return session

    def get(self, session_id: str, *, now: datetime) -> AdminSession | None:
        """Valid session for ``session_id`` or ``None``; refreshes the idle timer."""
        if not is_well_formed_token(session_id):
            return None
        key = _digest(session_id)
        with self._lock:
            session = self._sessions.get(key)
            if session is None:
                return None
            if self._expired(session, now):
                del self._sessions[key]
                return None
            refreshed = replace(session, last_seen_at=max(now, session.last_seen_at))
            self._sessions[key] = refreshed
            return refreshed

    def revoke(self, session_id: str) -> bool:
        """End a session immediately. ``False`` if it did not exist."""
        if not is_well_formed_token(session_id):
            return False
        with self._lock:
            return self._sessions.pop(_digest(session_id), None) is not None

    def count(self) -> int:
        with self._lock:
            return len(self._sessions)

    def _expired(self, session: AdminSession, now: datetime) -> bool:
        return (
            now - session.last_seen_at >= self._idle or now - session.created_at >= self._absolute
        )

    def _purge_expired(self, now: datetime) -> None:
        stale = [key for key, value in self._sessions.items() if self._expired(value, now)]
        for key in stale:
            del self._sessions[key]

    def __repr__(self) -> str:
        return "SessionStore()"
