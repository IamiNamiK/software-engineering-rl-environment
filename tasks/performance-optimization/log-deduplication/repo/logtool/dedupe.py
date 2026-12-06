"""Duplicate removal for normalized log entries."""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence

DEFAULT_KEY_FIELDS = ("level", "message")


def dedupe_entries(
    entries: Iterable[Mapping[str, object]],
    key_fields: Sequence[str] = DEFAULT_KEY_FIELDS,
) -> list[Mapping[str, object]]:
    """Return the first occurrence of every distinct entry."""
    unique: list[Mapping[str, object]] = []
    for entry in entries:
        key = tuple(entry.get(field) for field in key_fields)
        if not any(
            tuple(existing.get(field) for field in key_fields) == key
            for existing in unique
        ):
            unique.append(entry)
    return unique


def count_duplicates(
    entries: Iterable[Mapping[str, object]],
    key_fields: Sequence[str] = DEFAULT_KEY_FIELDS,
) -> int:
    """Return how many entries would be removed by :func:`dedupe_entries`."""
    materialized = list(entries)
    return len(materialized) - len(dedupe_entries(materialized, key_fields))
