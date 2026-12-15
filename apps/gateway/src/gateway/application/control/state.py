"""Process-local control plane state, held by ``Services.control`` (D1-10).

Sessions, login throttling and the cursor key live in process memory only; a restart ends
every session (D1 runs as one process, ADR-001).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from gateway.application.control.cursor import CursorCodec
from gateway.application.control.sessions import SessionStore
from gateway.platform.ratelimit import SlidingWindowLimiter

#: Login attempts per client address and window (ADR-023 AB-9, assumption for D1).
LOGIN_LIMIT_PER_CLIENT: Final = 10
#: Login attempts over all clients and window; bounds online guessing from many addresses.
LOGIN_LIMIT_GLOBAL: Final = 50
LOGIN_WINDOW_S: Final = 60.0


def _client_limiter() -> SlidingWindowLimiter:
    return SlidingWindowLimiter(LOGIN_LIMIT_PER_CLIENT, LOGIN_WINDOW_S)


def _global_limiter() -> SlidingWindowLimiter:
    return SlidingWindowLimiter(LOGIN_LIMIT_GLOBAL, LOGIN_WINDOW_S)


@dataclass(slots=True)
class ControlPlaneState:
    sessions: SessionStore = field(default_factory=SessionStore)
    login_per_client: SlidingWindowLimiter = field(default_factory=_client_limiter)
    login_global: SlidingWindowLimiter = field(default_factory=_global_limiter)
    cursors: CursorCodec = field(default_factory=CursorCodec)

    def __repr__(self) -> str:
        return "ControlPlaneState()"
