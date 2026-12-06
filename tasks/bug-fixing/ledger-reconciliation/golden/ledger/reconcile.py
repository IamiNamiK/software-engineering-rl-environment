"""Reference solution: deterministic ledger reconciliation."""

from __future__ import annotations

from typing import Iterable

from ledger.errors import DuplicateTransactionError, InvalidTransactionError
from ledger.models import Transaction

_VALID_KINDS = frozenset({"payment", "refund", "fee"})


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate(transaction: Transaction) -> None:
    if not isinstance(transaction.transaction_id, str) or not transaction.transaction_id.strip():
        raise InvalidTransactionError("transaction_id must be a non-empty string")
    if transaction.kind not in _VALID_KINDS:
        raise InvalidTransactionError(
            f"unsupported transaction kind: {transaction.kind!r}"
        )
    if not _is_integer(transaction.amount_cents):
        raise InvalidTransactionError("amount_cents must be an integer")
    if transaction.amount_cents <= 0:
        raise InvalidTransactionError("amount_cents must be strictly positive")
    if not _is_integer(transaction.sequence):
        raise InvalidTransactionError("sequence must be an integer")
    if transaction.sequence < 0:
        raise InvalidTransactionError("sequence must be non-negative")


def reconcile(
    transactions: Iterable[Transaction],
    opening_balance_cents: int,
) -> dict[str, int]:
    """Apply transactions in sequence order and return the balance after each one."""
    if not _is_integer(opening_balance_cents):
        raise InvalidTransactionError("opening_balance_cents must be an integer")

    batch = list(transactions)
    for transaction in batch:
        _validate(transaction)
    batch.sort(key=lambda item: (item.sequence, item.transaction_id))

    balances: dict[str, int] = {}
    balance = opening_balance_cents
    for transaction in batch:
        if transaction.transaction_id in balances:
            raise DuplicateTransactionError(
                f"duplicate transaction id: {transaction.transaction_id!r}"
            )
        if transaction.kind == "payment":
            balance += transaction.amount_cents
        else:
            balance -= transaction.amount_cents
        balances[transaction.transaction_id] = balance
    return balances
