"""Hidden grading suite for the query pipeline feature."""

from __future__ import annotations

import pytest

from querydsl import QuerySyntaxError, QueryTypeError, run_query


def records() -> list[dict]:
    return [
        {
            "id": 1,
            "name": "alpha",
            "amount": 120,
            "status": "open",
            "owner": {"team": "platform"},
        },
        {
            "id": 2,
            "name": "beta",
            "amount": 80.5,
            "status": "closed",
            "owner": {"team": "platform"},
        },
        {
            "id": 3,
            "name": "gamma",
            "amount": 300,
            "status": "open",
            "owner": {"team": "billing"},
        },
        {"id": 4, "name": "delta", "amount": 40, "status": "open", "owner": {}},
        {"id": 5, "name": "Epsilon", "amount": 200, "status": "closed"},
        {"id": 6, "name": "sphinx", "amount": 10, "status": "open", "owner": {"team": None}},
    ]


def ids(rows: list[dict]) -> list[int]:
    return [row["id"] for row in rows]


def test_returns_a_list_preserving_input_identity() -> None:
    rows = records()
    result = run_query(rows, "amount > 0")
    assert isinstance(result, list)
    assert len(result) == 6
    assert all(actual is expected for actual, expected in zip(result, rows))


def test_input_is_not_mutated() -> None:
    rows = records()
    snapshot = [dict(row) for row in rows]
    run_query(rows, "sort amount desc | limit 2")
    assert rows == snapshot


def test_numeric_filtering() -> None:
    assert ids(run_query(records(), "amount > 100")) == [1, 3, 5]
    assert ids(run_query(records(), "amount >= 200")) == [3, 5]
    assert ids(run_query(records(), "amount <= 80.5")) == [2, 4, 6]


def test_integer_and_decimal_equality() -> None:
    assert ids(run_query(records(), "amount == 120")) == [1]
    assert ids(run_query(records(), "amount == 120.0")) == [1]
    assert ids(run_query(records(), "amount == 80.5")) == [2]


def test_string_equality_and_inequality() -> None:
    assert ids(run_query(records(), "status == 'open'")) == [1, 3, 4, 6]
    assert ids(run_query(records(), "status != 'open'")) == [2, 5]


def test_contains_is_case_sensitive() -> None:
    assert ids(run_query(records(), "name contains 'a'")) == [1, 2, 3, 4]
    assert ids(run_query(records(), "name contains 'A'")) == []


def test_nested_field_resolution() -> None:
    assert ids(run_query(records(), "owner.team == 'platform'")) == [1, 2]
    assert ids(run_query(records(), "owner.team contains 'plat'")) == [1, 2]


def test_missing_fields_behave_like_null() -> None:
    assert ids(run_query(records(), "owner.team == null")) == [4, 5, 6]
    assert ids(run_query(records(), "owner.team != 'platform'")) == [3, 4, 5, 6]
    assert run_query(records(), "unknown > 1") == []


def test_ordering_excludes_missing_values() -> None:
    assert ids(run_query(records(), "owner.team > 'a'")) == [1, 2, 3]


def test_quoted_null_is_a_string_literal() -> None:
    assert run_query(records(), "status == 'null'") == []


def test_and_binds_tighter_than_or() -> None:
    assert ids(run_query(records(), "status == 'closed' and amount > 100 or id == 1")) == [1, 5]
    assert ids(run_query(records(), "id == 1 or id == 2 and amount > 100")) == [1]


def test_boolean_comparisons() -> None:
    flags = [{"id": 1, "active": True}, {"id": 2, "active": False}]
    assert ids(run_query(flags, "active == true")) == [1]
    assert ids(run_query(flags, "active != true")) == [2]


def test_sort_ascending_and_descending() -> None:
    assert ids(run_query(records(), "sort amount")) == [6, 4, 2, 1, 5, 3]
    assert ids(run_query(records(), "sort amount desc")) == [3, 5, 1, 2, 4, 6]


def test_sort_keeps_missing_values_last() -> None:
    assert ids(run_query(records(), "sort owner.team")) == [3, 1, 2, 4, 5, 6]
    assert ids(run_query(records(), "sort owner.team desc")) == [1, 2, 3, 4, 5, 6]


def test_sort_is_stable() -> None:
    assert ids(run_query(records(), "sort status")) == [2, 5, 1, 3, 4, 6]


def test_limit_clause() -> None:
    assert ids(run_query(records(), "sort amount desc | limit 2")) == [3, 5]
    assert run_query(records(), "limit 0") == []


def test_pipeline_composition() -> None:
    assert ids(run_query(records(), "status == 'open' | sort amount desc | limit 2")) == [3, 1]
    assert ids(run_query(records(), "status == 'open' | amount > 100")) == [1, 3]


def test_filter_can_return_no_rows() -> None:
    assert run_query(records(), "status == 'archived'") == []


@pytest.mark.parametrize(
    "query",
    [
        "amount == '100'",
        "name > 10",
        "status == 5",
        "amount contains '1'",
        "name contains 5",
    ],
)
def test_incompatible_comparisons_raise_type_errors(query: str) -> None:
    with pytest.raises(QueryTypeError):
        run_query(records(), query)


def test_ordering_booleans_is_rejected() -> None:
    with pytest.raises(QueryTypeError):
        run_query([{"id": 1, "active": True}], "active > false")


@pytest.mark.parametrize(
    "rows",
    [
        [{"id": 1, "value": 2}, {"id": 2, "value": "a"}],
        [{"id": 1, "value": True}],
    ],
)
def test_sorting_mixed_or_unsupported_types_is_rejected(rows: list[dict]) -> None:
    with pytest.raises(QueryTypeError):
        run_query(rows, "sort value")


def test_non_mapping_records_are_rejected() -> None:
    with pytest.raises(QueryTypeError):
        run_query([{"id": 1}, "not-a-record"], "id == 1")  # type: ignore[list-item]


@pytest.mark.parametrize(
    "query",
    [
        "",
        "   ",
        "status == 'open' |",
        "| status == 'open'",
        "amount =~ 10",
        "amount >",
        "amount - 10",
        "amount 10",
        "amount > banana",
        "name == 'alpha",
        "and == 1",
        "sort",
        "sort amount sideways",
        "sort amount desc extra",
        "sort null",
        "limit",
        "limit -1",
        "limit 1.5",
        "limit 2 3",
    ],
)
def test_malformed_queries_raise_syntax_errors(query: str) -> None:
    with pytest.raises(QuerySyntaxError):
        run_query(records(), query)


def test_non_string_query_is_rejected() -> None:
    with pytest.raises(QuerySyntaxError):
        run_query(records(), 42)  # type: ignore[arg-type]
