"""Cached readiness probes (security review egress-providers-01, ADR-003 item 4).

``/health/ready`` must not hit the classifier runtime on every poll, and parallel polls must not
pile up behind a slow runtime. ``CachedProbe`` keeps the last answer for a short time and runs
at most one probe at a time; a caller that finds a probe running gets the last answer (false
before the first one). Logs carry the event name and the component only, never text.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Final

logger = logging.getLogger("gateway.readiness")

#: How long a probe answer stays valid, in seconds.
PROBE_TTL_S: Final = 10.0


class CachedProbe:
    def __init__(
        self,
        probe: Callable[[], bool],
        *,
        name: str,
        ttl_s: float = PROBE_TTL_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._probe = probe
        self._name = name
        self._ttl_s = ttl_s
        self._clock = clock
        self._lock = threading.Lock()
        self._ready = False
        self._checked_at: float | None = None

    def __call__(self) -> bool:
        if not self._lock.acquire(blocking=False):
            return self._ready
        try:
            checked_at = self._checked_at
            if checked_at is not None and self._clock() - checked_at < self._ttl_s:
                return self._ready
            try:
                ready = self._probe() is True
            except Exception:  # noqa: BLE001 - a failing probe means: not ready
                ready = False
            if checked_at is None or ready != self._ready:
                if ready:
                    logger.info("component_ready", extra={"component": self._name})
                else:
                    logger.warning("component_not_ready", extra={"component": self._name})
            self._ready = ready
            self._checked_at = self._clock()
            return ready
        finally:
            self._lock.release()
