"""Hidden grading suite for the log deduplication task."""

from __future__ import annotations

import pytest

from logtool import count_duplicates, dedupe_entries


def entry(level: str, message: str, timestamp: str = "2026-01-01T00:00:00Z") -> dict:
    return {"level": level, "message": message, "timestamp": timestamp}


def test_empty_stream() -> None:
    assert dedupe_entries([]) == []
    assert count_duplicates([]) == 0


def test_preserves_first_occurrence_order() -> None:
    stream = [entry("warn", "a"), entry("error", "b"), entry("warn", "a")]
    result = dedupe_entries(stream)
    assert [(item["level"], item["message"]) for item in result] == [
        ("warn", "a"),
        ("error", "b"),
    ]


def test_returns_original_mapping_objects() -> None:
    first = entry("info", "started")
    duplicate = entry("info", "started", timestamp="2026-01-01T00:00:05Z")
    result = dedupe_entries([first, duplicate])
    assert len(result) == 1
    assert result[0] is first


def test_non_key_fields_do_not_affect_identity() -> None:
    stream = [
        entry("info", "started", timestamp="2026-01-01T00:00:00Z"),
        entry("info", "started", timestamp="2026-01-01T00:00:09Z"),
    ]
    assert len(dedupe_entries(stream)) == 1


def test_custom_key_fields() -> None:
    stream = [
        {"service": "api", "message": "boom"},
        {"service": "worker", "message": "boom"},
        {"service": "api", "message": "boom"},
    ]
    assert len(dedupe_entries(stream, key_fields=("service",))) == 2
    assert len(dedupe_entries(stream, key_fields=("service", "message"))) == 2


def test_count_duplicates_matches_dedupe_length() -> None:
    stream = [entry("a", "1"), entry("a", "1"), entry("b", "2"), entry("a", "1")]
    assert count_duplicates(stream) == 2
    assert len(dedupe_entries(stream)) == 2


def test_generator_input() -> None:
    stream = (entry("a" if index % 2 == 0 else "b", str(index % 4)) for index in range(12))
    result = dedupe_entries(stream)
    assert len(result) == 4


def test_all_entries_identical() -> None:
    stream = [entry("error", "disk full") for _ in range(25)]
    assert len(dedupe_entries(stream)) == 1


def test_no_duplicates() -> None:
    stream = [entry("info", f"event-{index}") for index in range(9)]
    assert len(dedupe_entries(stream)) == 9
    assert count_duplicates(stream) == 0


def test_none_values_are_valid_keys() -> None:
    stream = [{"level": None, "message": None}, {"level": None, "message": None}]
    assert len(dedupe_entries(stream)) == 1


def test_missing_key_field_raises_key_error() -> None:
    with pytest.raises(KeyError):
        dedupe_entries([{"level": "info"}])


def test_empty_key_fields_rejected() -> None:
    with pytest.raises(ValueError):
        dedupe_entries([entry("info", "hello")], key_fields=())


def test_medium_stream_keeps_semantics() -> None:
    stream = [entry("info", f"message-{index % 40}") for index in range(320)]
    result = dedupe_entries(stream)
    assert len(result) == 40
    assert [item["message"] for item in result] == [f"message-{index}" for index in range(40)]
    assert count_duplicates(stream) == 280
