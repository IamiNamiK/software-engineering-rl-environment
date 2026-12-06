"""Ledger data structures."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Transaction:
    """A single movement of money, expressed as a positive magnitude in cents."""

    transaction_id: str
    kind: str
    amount_cents: int
    sequence: int
