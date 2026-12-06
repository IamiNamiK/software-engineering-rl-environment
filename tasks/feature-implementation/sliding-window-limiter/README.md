# Implement a thread-safe sliding window rate limiter

The API gateway needs per-tenant request limiting. `ratelimit.SlidingWindowLimiter` is
declared but every method raises `NotImplementedError`. Implement it.

## API

```python
from ratelimit import SlidingWindowLimiter

limiter = SlidingWindowLimiter(limit=3, window_seconds=10.0)
limiter.allow("tenant-a")      # True
limiter.remaining("tenant-a")  # 2
limiter.retry_after("tenant-a")  # 0.0
limiter.reset("tenant-a")      # forget the tenant's history
limiter.reset()                # forget everything
```

```python
class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic): ...
    def allow(self, key: str) -> bool: ...
    def remaining(self, key: str) -> int: ...
    def retry_after(self, key: str) -> float: ...
    def reset(self, key: str | None = None) -> None: ...
```

## Semantics

- The limiter is a **sliding window**, not a fixed bucket. A request is admitted when
  the key has produced fewer than `limit` admitted requests in the interval
  `(now - window_seconds, now]`.
- An event recorded at time `t` stops counting when `now >= t + window_seconds`. At
  exactly `now == t + window_seconds` it is expired, so the key can be admitted again.
- Every admitted request counts, including the one that just returned `True`.
- Rejected requests are not recorded; they must not extend the window.
- `allow(key)` returns `True` when admitted and `False` when the key is saturated.
- `remaining(key)` returns how many requests the key can still make right now,
  between `0` and `limit`.
- `retry_after(key)` returns `0.0` when the key can be admitted now, otherwise the
  number of seconds until the oldest recorded request expires (`oldest + window - now`).
- `reset(key)` clears one key's history. `reset()` with no argument clears every key.
  Resetting an unknown key is a no-op.
- Keys are independent: activity for one key never affects another.
- Expired history must not accumulate in memory without bound.
- The limiter must be safe for concurrent use from multiple threads. The injected
  `clock` is the only time source; never read the wall clock directly.

## Validation

- `limit` must be a positive integer; booleans are not integers. Otherwise `ValueError`.
- `window_seconds` must be a positive number (int or float). Otherwise `ValueError`.
- `clock` must be callable, otherwise `TypeError`.
- `key` must be a non-empty string in `allow`, `remaining`, and `retry_after`, and in
  `reset` when an explicit key is given. Otherwise `ValueError`.

## Example

```python
limiter = SlidingWindowLimiter(limit=2, window_seconds=60, clock=fake_clock)
limiter.allow("a")          # True
limiter.allow("a")          # True
limiter.allow("a")          # False
limiter.remaining("a")      # 0
limiter.retry_after("a")    # 60.0
```

## Constraints

- Python 3.10+ standard library only.
- `from ratelimit import SlidingWindowLimiter` must keep working.
- Do not change the constructor signature or method names.
