"""Ledger error types."""

from __future__ import annotations


class LedgerError(Exception):
    """Base class for ledger failures."""


class DuplicateTransactionError(LedgerError):
    """Raised when a batch contains the same transaction identifier twice."""


class InvalidTransactionError(LedgerError):
    """Raised when a transaction or opening balance violates the contract."""
