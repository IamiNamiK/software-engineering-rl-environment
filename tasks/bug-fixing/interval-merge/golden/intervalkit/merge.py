"""Reference solution: merge closed integer intervals."""

from __future__ import annotations

from typing import Iterable


def _normalize(interval: object) -> tuple[int, int]:
    try:
        start, end = interval  # type: ignore[misc]
    except (TypeError, ValueError):
        raise ValueError(
            f"interval must be a two-element sequence of integers: {interval!r}"
        ) from None
    for value in (start, end):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(
                f"interval bounds must be integers: {interval!r}"
            )
    if start > end:
        raise ValueError(f"interval start {start} is greater than end {end}")
    return start, end


def merge_intervals(intervals: Iterable[object]) -> list[tuple[int, int]]:
    """Merge overlapping or adjacent closed intervals into a sorted list."""
    normalized = sorted(_normalize(interval) for interval in intervals)
    if not normalized:
        return []

    merged: list[tuple[int, int]] = [normalized[0]]
    for start, end in normalized[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end + 1:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged
