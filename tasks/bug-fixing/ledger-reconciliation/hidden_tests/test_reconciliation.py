"""Hidden grading suite for the ledger reconciliation task."""

from __future__ import annotations

import pytest

from ledger import DuplicateTransactionError, InvalidTransactionError, Transaction, reconcile


def transaction(
    transaction_id: str,
    kind: str,
    amount_cents: int,
    sequence: int,
) -> Transaction:
    return Transaction(
        transaction_id=transaction_id,
        kind=kind,
        amount_cents=amount_cents,
        sequence=sequence,
    )


def test_empty_batch_returns_empty_mapping() -> None:
    assert reconcile([], 1_000) == {}


def test_payment_increases_balance() -> None:
    assert reconcile([transaction("pay-1", "payment", 250, 1)], 100) == {"pay-1": 350}


def test_refund_decreases_balance() -> None:
    assert reconcile([transaction("ref-1", "refund", 40, 1)], 500) == {"ref-1": 460}


def test_fee_decreases_balance() -> None:
    assert reconcile([transaction("fee-1", "fee", 15, 1)], 500) == {"fee-1": 485}


def test_transactions_are_applied_in_sequence_order() -> None:
    batch = [
        transaction("second", "payment", 200, 2),
        transaction("first", "payment", 100, 1),
    ]
    assert reconcile(batch, 0) == {"first": 100, "second": 300}


def test_input_order_does_not_change_the_result() -> None:
    batch = [
        transaction("a", "payment", 100, 1),
        transaction("b", "fee", 25, 2),
        transaction("c", "refund", 10, 3),
    ]
    forward = reconcile(batch, 500)
    backward = reconcile(list(reversed(batch)), 500)
    assert forward == backward == {"a": 600, "b": 575, "c": 565}


def test_sequence_ties_are_broken_by_identifier() -> None:
    batch = [
        transaction("zeta", "payment", 10, 1),
        transaction("alpha", "payment", 20, 1),
    ]
    assert reconcile(batch, 0) == {"alpha": 20, "zeta": 30}


def test_negative_running_balance_is_allowed() -> None:
    assert reconcile([transaction("fee-1", "fee", 500, 1)], 100) == {"fee-1": -400}


def test_duplicate_identifiers_are_rejected() -> None:
    batch = [
        transaction("dup", "payment", 10, 1),
        transaction("dup", "fee", 5, 2),
    ]
    with pytest.raises(DuplicateTransactionError):
        reconcile(batch, 0)


def test_negative_amount_is_rejected() -> None:
    with pytest.raises(InvalidTransactionError):
        reconcile([transaction("x", "payment", -10, 1)], 0)


def test_zero_amount_is_rejected() -> None:
    with pytest.raises(InvalidTransactionError):
        reconcile([transaction("x", "payment", 0, 1)], 0)


def test_boolean_amount_is_rejected() -> None:
    with pytest.raises(InvalidTransactionError):
        reconcile([transaction("x", "payment", True, 1)], 0)


def test_unknown_kind_is_rejected() -> None:
    with pytest.raises(InvalidTransactionError):
        reconcile([transaction("x", "transfer", 10, 1)], 0)


def test_empty_identifier_is_rejected() -> None:
    with pytest.raises(InvalidTransactionError):
        reconcile([transaction("", "payment", 10, 1)], 0)


def test_negative_sequence_is_rejected() -> None:
    with pytest.raises(InvalidTransactionError):
        reconcile([transaction("x", "payment", 10, -1)], 0)


def test_non_integer_opening_balance_is_rejected() -> None:
    with pytest.raises(InvalidTransactionError):
        reconcile([], "1000")  # type: ignore[arg-type]


def test_input_list_is_not_reordered() -> None:
    batch = [
        transaction("b", "payment", 10, 2),
        transaction("a", "payment", 20, 1),
    ]
    snapshot = list(batch)
    reconcile(batch, 0)
    assert batch == snapshot
