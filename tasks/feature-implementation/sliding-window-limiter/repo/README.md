# ratelimit

Per-key request limiting for the API gateway.

```python
from ratelimit import SlidingWindowLimiter

limiter = SlidingWindowLimiter(limit=100, window_seconds=60)
if not limiter.allow("tenant-a"):
    retry_in = limiter.retry_after("tenant-a")
```

The implementation is pending; see the task requirements for the exact semantics.
