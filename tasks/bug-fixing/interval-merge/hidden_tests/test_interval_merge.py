"""Hidden grading suite for the interval merge task."""

from __future__ import annotations

import pytest

from intervalkit import merge_intervals


def test_empty_input_returns_empty_list() -> None:
    assert merge_intervals([]) == []


def test_single_interval_is_preserved() -> None:
    assert merge_intervals([(2, 4)]) == [(2, 4)]


def test_unsorted_input_is_sorted_before_merging() -> None:
    assert merge_intervals([(5, 7), (1, 3), (2, 6)]) == [(1, 7)]


def test_separated_intervals_are_not_merged() -> None:
    assert merge_intervals([(1, 2), (10, 12)]) == [(1, 2), (10, 12)]


def test_touching_intervals_are_merged() -> None:
    assert merge_intervals([(1, 3), (4, 5)]) == [(1, 5)]


def test_nested_and_duplicate_intervals_collapse() -> None:
    assert merge_intervals([(1, 10), (2, 3), (2, 3), (4, 5)]) == [(1, 10)]


def test_single_element_intervals() -> None:
    assert merge_intervals([(3, 3), (3, 3), (9, 9)]) == [(3, 3), (9, 9)]


def test_negative_coordinates() -> None:
    assert merge_intervals([(-5, -1), (-2, 2)]) == [(-5, 2)]


def test_result_contains_tuples() -> None:
    result = merge_intervals([(1, 2), (3, 4)])
    assert all(isinstance(item, tuple) and len(item) == 2 for item in result)
    assert result == [(1, 4)]


def test_input_sequence_is_not_mutated() -> None:
    data = [(5, 6), (1, 2)]
    snapshot = list(data)
    merge_intervals(data)
    assert data == snapshot


def test_accepts_generators() -> None:
    assert merge_intervals(iter([(3, 4), (1, 2)])) == [(1, 4)]


def test_rejects_inverted_interval() -> None:
    with pytest.raises(ValueError):
        merge_intervals([(4, 1)])


def test_rejects_malformed_interval() -> None:
    with pytest.raises(ValueError):
        merge_intervals([(1, 2, 3)])


def test_rejects_non_integer_bounds() -> None:
    with pytest.raises(ValueError):
        merge_intervals([(1, "2")])
