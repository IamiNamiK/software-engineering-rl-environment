"""Ledger reconciliation."""

from __future__ import annotations

from typing import Iterable

from ledger.models import Transaction


def reconcile(
    transactions: Iterable[Transaction],
    opening_balance_cents: int,
) -> dict[str, int]:
    """Apply transactions and return the balance after each one."""
    balances: dict[str, int] = {}
    balance = opening_balance_cents

    for transaction in transactions:
        if transaction.kind == "refund":
            balance += transaction.amount_cents
        else:
            balance -= transaction.amount_cents
        balances[transaction.transaction_id] = balance

    return balances
