"""Hidden grading suite for the sliding window limiter."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from ratelimit import SlidingWindowLimiter


class FakeClock:
    def __init__(self, now: float = 0.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_admits_up_to_the_limit() -> None:
    limiter = SlidingWindowLimiter(3, 10.0, FakeClock())
    assert [limiter.allow("tenant") for _ in range(4)] == [True, True, True, False]


def test_rejected_requests_do_not_consume_capacity() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(1, 10.0, clock)
    assert limiter.allow("tenant") is True
    assert limiter.allow("tenant") is False
    assert limiter.allow("tenant") is False
    clock.advance(10.0)
    assert limiter.allow("tenant") is True


def test_keys_are_isolated() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(2, 30.0, clock)
    assert limiter.allow("a") is True
    assert limiter.allow("a") is True
    assert limiter.allow("a") is False
    assert limiter.allow("b") is True
    assert limiter.remaining("a") == 0
    assert limiter.remaining("b") == 1


def test_events_expire_exactly_at_the_window_boundary() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(1, 10.0, clock)
    limiter.allow("tenant")
    clock.advance(9.999)
    assert limiter.allow("tenant") is False
    clock.advance(0.001)
    assert limiter.allow("tenant") is True


def test_window_slides_instead_of_resetting() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(2, 10.0, clock)
    assert limiter.allow("tenant") is True
    clock.advance(5.0)
    assert limiter.allow("tenant") is True
    assert limiter.allow("tenant") is False
    clock.advance(5.0)
    assert limiter.allow("tenant") is True
    assert limiter.allow("tenant") is False
    assert limiter.allow("tenant") is False


def test_remaining_reports_capacity() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(3, 20.0, clock)
    assert limiter.remaining("tenant") == 3
    limiter.allow("tenant")
    assert limiter.remaining("tenant") == 2
    clock.advance(20.0)
    assert limiter.remaining("tenant") == 3


def test_retry_after_is_zero_when_capacity_exists() -> None:
    limiter = SlidingWindowLimiter(2, 10.0, FakeClock())
    assert limiter.retry_after("tenant") == 0.0
    limiter.allow("tenant")
    assert limiter.retry_after("tenant") == 0.0


def test_retry_after_reports_time_until_oldest_expires() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(2, 10.0, clock)
    limiter.allow("tenant")
    clock.advance(4.0)
    limiter.allow("tenant")
    assert limiter.retry_after("tenant") == pytest.approx(6.0)
    clock.advance(6.0)
    assert limiter.retry_after("tenant") == 0.0


def test_reset_single_key() -> None:
    limiter = SlidingWindowLimiter(1, 60.0, FakeClock())
    limiter.allow("a")
    limiter.allow("b")
    limiter.reset("a")
    assert limiter.remaining("a") == 1
    assert limiter.remaining("b") == 0


def test_reset_all_keys() -> None:
    limiter = SlidingWindowLimiter(1, 60.0, FakeClock())
    limiter.allow("a")
    limiter.allow("b")
    limiter.reset()
    assert limiter.remaining("a") == 1
    assert limiter.remaining("b") == 1


def test_reset_of_unknown_key_is_a_no_op() -> None:
    limiter = SlidingWindowLimiter(1, 60.0, FakeClock())
    limiter.reset("missing")
    assert limiter.remaining("missing") == 1


@pytest.mark.parametrize("limit", [0, -1, True, 2.5, "3"])
def test_invalid_limit_is_rejected(limit: object) -> None:
    with pytest.raises(ValueError):
        SlidingWindowLimiter(limit, 10.0)  # type: ignore[arg-type]


@pytest.mark.parametrize("window", [0, -1, True, "10"])
def test_invalid_window_is_rejected(window: object) -> None:
    with pytest.raises(ValueError):
        SlidingWindowLimiter(1, window)  # type: ignore[arg-type]


def test_non_callable_clock_is_rejected() -> None:
    with pytest.raises(TypeError):
        SlidingWindowLimiter(1, 10.0, clock=42)  # type: ignore[arg-type]


@pytest.mark.parametrize("key", ["", None, 7])
def test_invalid_keys_are_rejected(key: object) -> None:
    limiter = SlidingWindowLimiter(1, 10.0, FakeClock())
    with pytest.raises(ValueError):
        limiter.allow(key)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        limiter.remaining(key)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        limiter.retry_after(key)  # type: ignore[arg-type]


def test_invalid_reset_key_is_rejected() -> None:
    limiter = SlidingWindowLimiter(1, 10.0, FakeClock())
    with pytest.raises(ValueError):
        limiter.reset(7)  # type: ignore[arg-type]


def test_concurrent_admissions_never_exceed_the_limit() -> None:
    limit = 20
    limiter = SlidingWindowLimiter(limit, 10.0, FakeClock())

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: limiter.allow("tenant"), range(200)))

    assert sum(results) == limit
    assert limiter.remaining("tenant") == 0
    assert limiter.retry_after("tenant") == pytest.approx(10.0)
