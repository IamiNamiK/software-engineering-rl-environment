# Deduplicate a log stream

`logtool.dedupe_entries` removes duplicate log entries while preserving the order in
which unique entries first appeared. The shipped implementation scans the growing
output list for every incoming entry, which is quadratic and far too slow for
production log volumes.

## Requirements

Keep the public API and its semantics unchanged:

```python
from logtool import dedupe_entries, count_duplicates

dedupe_entries(entries, key_fields=("level", "message")) -> list[dict]
count_duplicates(entries, key_fields=("level", "message")) -> int
```

1. `entries` is an iterable of mappings. Two entries are duplicates when their values
   for every field in `key_fields` are equal.
2. `dedupe_entries` returns the first occurrence of each distinct key, in first-seen
   order, as the **original mapping objects** (not copies).
3. `count_duplicates` returns the number of entries removed by deduplication, i.e.
   `len(entries) - len(dedupe_entries(...))` for lists and equivalent for any
   single-pass iterable.
4. Both functions accept any iterable, including generators, and must not mutate the
   input entries.
5. Raise `KeyError` when an entry does not contain one of the requested key fields.
6. Raise `ValueError` when `key_fields` is empty.
7. Key values are hashable scalars in practice (strings, numbers, `None`).

## Performance requirement

The grading benchmark feeds 2,000 entries with roughly 30% duplicates and requires a
median runtime of **80 ms or less**. The reference implementation completes it in a
few milliseconds. There is no requirement on memory beyond the task's container limit.

## Constraints

- Python 3.10+ standard library only.
- `from logtool import dedupe_entries, count_duplicates` must keep working.
- Results must be identical to the shipped semantics; this is an optimization task, not
  a redesign.
