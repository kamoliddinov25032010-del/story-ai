"""Sliding-window rate limiter.

In-memory implementation: correct for a single backend process. When running
more than one instance on Railway, swap in a Redis-backed limiter that
implements the same `hit()` signature (a REDIS_URL setting would be added with it).
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Callable

from app.errors import RateLimited


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._calls = 0
        self._purge_every = 1024  # keys of idle clients are dropped periodically, so memory stays bounded

    def hit(self, key: str) -> None:
        """Record a request for `key`; raise RateLimited when over the limit."""
        now = self._clock()
        with self._lock:
            self._calls += 1
            due = self._calls % self._purge_every == 0
        if due:
            self.purge_idle()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                raise RateLimited(retry_after=int(self.window - (now - q[0])) + 1)
            q.append(now)

    def purge_idle(self) -> None:
        """Drop keys with no recent hits so memory stays bounded."""
        now = self._clock()
        with self._lock:
            for key in [k for k, q in self._hits.items() if not q or now - q[-1] >= self.window]:
                del self._hits[key]
