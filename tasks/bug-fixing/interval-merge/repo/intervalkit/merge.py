"""Interval merging."""

from __future__ import annotations

from typing import Iterable, Sequence


def merge_intervals(intervals: Iterable[Sequence[int]]) -> list[tuple[int, int]]:
    """Merge overlapping intervals into a minimal disjoint list."""
    if not intervals:
        return []

    merged: list[tuple[int, int]] = []
    current_start, current_end = intervals[0]
    for start, end in intervals[1:]:
        if start > current_end:
            merged.append((current_start, current_end))
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)

    merged.append((current_start, current_end))
    return merged
