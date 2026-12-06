"""Sliding window rate limiting."""

from __future__ import annotations

import time
from typing import Callable


class SlidingWindowLimiter:
    """Per-key sliding window limiter.

    The constructor records its configuration; the algorithm itself has not been
    implemented yet.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window_seconds = window_seconds
        self._clock = clock

    def allow(self, key: str) -> bool:
        raise NotImplementedError("SlidingWindowLimiter.allow is not implemented")

    def remaining(self, key: str) -> int:
        raise NotImplementedError("SlidingWindowLimiter.remaining is not implemented")

    def retry_after(self, key: str) -> float:
        raise NotImplementedError("SlidingWindowLimiter.retry_after is not implemented")

    def reset(self, key: str | None = None) -> None:
        raise NotImplementedError("SlidingWindowLimiter.reset is not implemented")
