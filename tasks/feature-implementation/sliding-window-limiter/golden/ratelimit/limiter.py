"""Reference solution: per-key sliding window rate limiting."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Callable


class SlidingWindowLimiter:
    """Thread-safe, per-key sliding window limiter."""

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("limit must be an integer")
        if limit < 1:
            raise ValueError("limit must be positive")
        if isinstance(window_seconds, bool) or not isinstance(window_seconds, (int, float)):
            raise ValueError("window_seconds must be numeric")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        if not callable(clock):
            raise TypeError("clock must be callable")

        self._limit = limit
        self._window = float(window_seconds)
        self._clock = clock
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _validate_key(key: str) -> None:
        if not isinstance(key, str) or not key:
            raise ValueError("key must be a non-empty string")

    def _prune(self, bucket: deque[float], now: float) -> None:
        threshold = now - self._window
        while bucket and bucket[0] <= threshold:
            bucket.popleft()

    def allow(self, key: str) -> bool:
        self._validate_key(key)
        with self._lock:
            now = self._clock()
            bucket = self._events.setdefault(key, deque())
            self._prune(bucket, now)
            if len(bucket) >= self._limit:
                return False
            bucket.append(now)
            return True

    def remaining(self, key: str) -> int:
        self._validate_key(key)
        with self._lock:
            now = self._clock()
            bucket = self._events.get(key)
            if bucket is None:
                return self._limit
            self._prune(bucket, now)
            return max(0, self._limit - len(bucket))

    def retry_after(self, key: str) -> float:
        self._validate_key(key)
        with self._lock:
            now = self._clock()
            bucket = self._events.get(key)
            if bucket is None:
                return 0.0
            self._prune(bucket, now)
            if len(bucket) < self._limit:
                return 0.0
            return max(0.0, bucket[0] + self._window - now)

    def reset(self, key: str | None = None) -> None:
        if key is None:
            with self._lock:
                self._events.clear()
            return
        self._validate_key(key)
        with self._lock:
            self._events.pop(key, None)
