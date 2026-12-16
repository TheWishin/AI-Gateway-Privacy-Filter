"""Process-local sliding-window limiter (D1: preview, login; ADR-023 AB-9). Not shared across
processes; replaced by Valkey-backed counters in R1 (COST-01)."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    def __init__(
        self, limit: int, window_s: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        if limit < 1 or window_s <= 0:
            raise ValueError("invalid limiter settings")
        self._limit = limit
        self._window = window_s
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> int | None:
        """Register a hit. Returns ``None`` if allowed, else seconds until a retry makes sense."""
        now = self._clock()
        with self._lock:
            window = self._hits.setdefault(key, deque())
            while window and now - window[0] >= self._window:
                window.popleft()
            if len(window) >= self._limit:
                return max(1, int(self._window - (now - window[0])) + 1)
            window.append(now)
            if len(self._hits) > 10_000:
                self._evict(now)
            return None

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def _evict(self, now: float) -> None:
        stale = [k for k, w in self._hits.items() if not w or now - w[-1] >= self._window]
        for key in stale:
            del self._hits[key]
