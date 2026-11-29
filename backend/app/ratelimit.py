"""Day 24 (FR-P3): a sliding-window request limit per key, held in memory (nothing is written down)."""
from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable
from threading import Lock


class RateLimiter:
    def __init__(self, limit: int, window_s: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.limit, self.window_s, self.clock = limit, window_s, clock           # limit <= 0 = no limit
        self._calls: dict[str, deque] = {}
        self._lock, self._swept = Lock(), clock()

    def check(self, key: str) -> int:
        """Count this call. 0 if it is allowed, otherwise the whole seconds to wait."""
        if self.limit <= 0:
            return 0
        with self._lock:
            now = self.clock()
            if now - self._swept >= self.window_s:             # forget keys that have been quiet for a window
                self._calls = {k: q for k, q in self._calls.items() if q and now - q[-1] < self.window_s}
                self._swept = now
            calls = self._calls.setdefault(key, deque())
            while calls and now - calls[0] >= self.window_s:
                calls.popleft()
            if len(calls) >= self.limit:
                return max(1, math.ceil(self.window_s - (now - calls[0])))
            calls.append(now)
            return 0
