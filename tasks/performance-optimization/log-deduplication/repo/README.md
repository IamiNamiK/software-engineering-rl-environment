# logtool

Helpers for normalizing application log streams.

```python
from logtool import count_duplicates, dedupe_entries

entries = [
    {"level": "error", "message": "timeout", "timestamp": "2026-01-01T00:00:00Z"},
    {"level": "error", "message": "timeout", "timestamp": "2026-01-01T00:00:01Z"},
]
dedupe_entries(entries)
count_duplicates(entries)
```
