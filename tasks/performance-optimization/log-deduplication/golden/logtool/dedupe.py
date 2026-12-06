"""Reference solution: single-pass deduplication with a hash set."""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence

DEFAULT_KEY_FIELDS = ("level", "message")


def _compose_key(
    entry: Mapping[str, object],
    key_fields: Sequence[str],
) -> tuple[object, ...]:
    try:
        return tuple(entry[field] for field in key_fields)
    except KeyError as exc:
        raise KeyError(f"entry is missing key field: {exc.args[0]!r}") from None


def _validate_key_fields(key_fields: Sequence[str]) -> None:
    if not key_fields:
        raise ValueError("key_fields must not be empty")


def dedupe_entries(
    entries: Iterable[Mapping[str, object]],
    key_fields: Sequence[str] = DEFAULT_KEY_FIELDS,
) -> list[Mapping[str, object]]:
    """Return the first occurrence of every distinct entry in first-seen order."""
    _validate_key_fields(key_fields)
    seen: set[tuple[object, ...]] = set()
    unique: list[Mapping[str, object]] = []
    for entry in entries:
        key = _compose_key(entry, key_fields)
        if key in seen:
            continue
        seen.add(key)
        unique.append(entry)
    return unique


def count_duplicates(
    entries: Iterable[Mapping[str, object]],
    key_fields: Sequence[str] = DEFAULT_KEY_FIELDS,
) -> int:
    """Count entries whose key was already observed earlier in the stream."""
    _validate_key_fields(key_fields)
    seen: set[tuple[object, ...]] = set()
    duplicates = 0
    for entry in entries:
        key = _compose_key(entry, key_fields)
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)
    return duplicates
