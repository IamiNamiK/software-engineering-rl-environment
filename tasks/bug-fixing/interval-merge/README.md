# Merge overlapping intervals

The `intervalkit` package merges a collection of closed integer intervals into the
smallest possible list of disjoint intervals. The current implementation passes the
simple examples in its own test suite but fails on realistic input.

## Requirements

Implement `merge_intervals(intervals)` in `intervalkit/merge.py` with the following
behavior:

1. Accept any iterable of two-element sequences of integers. Return a list of
   two-element tuples of integers.
2. Intervals are **closed**: `(start, end)` covers every integer `n` with
   `start <= n <= end`.
3. Intervals that overlap **or touch** must be merged. `(1, 3)` and `(4, 5)` touch
   because there is no integer gap between them, so the result is `(1, 5)`.
4. The input may arrive in any order. The returned list must be sorted by start value.
5. `(2, 2)` is a valid single-element interval and must be preserved.
6. Return an empty list for empty input.
7. Input is read-only: do not mutate the caller's list or its elements.
8. Raise `ValueError` when an interval is not a two-element sequence of integers, or
   when `start > end`. Raise `ValueError` for containers with the wrong element count.

## Examples

```python
merge_intervals([])                                  == []
merge_intervals([(2, 4)])                            == [(2, 4)]
merge_intervals([(5, 7), (1, 3), (2, 6)])            == [(1, 7)]
merge_intervals([(1, 3), (4, 5)])                    == [(1, 5)]
merge_intervals([(1, 10), (2, 3), (2, 3), (4, 5)])   == [(1, 10)]
merge_intervals([(-5, -1), (-2, 2)])                 == [(-5, 2)]
```

## Constraints

- Python 3.10+ standard library only.
- The public import path `from intervalkit import merge_intervals` must keep working.
- The package must remain importable without side effects.

Run the package's own tests as a starting point, but treat the requirements above as
the authority; the visible tests do not cover every rule.
