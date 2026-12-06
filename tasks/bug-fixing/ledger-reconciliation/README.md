# Reconcile a transaction ledger

`ledger.reconcile` applies a batch of transactions to an opening balance and returns
the balance after each transaction. The current implementation produces incorrect
balances for batches that arrive out of order and silently accepts invalid input.

## Requirements

Implement `reconcile(transactions, opening_balance_cents)` in `ledger/reconcile.py`.

1. `transactions` is an iterable of `ledger.models.Transaction` objects with the
   fields `transaction_id`, `kind`, `amount_cents`, and `sequence`.
2. Apply transactions in ascending `(sequence, transaction_id)` order, regardless of
   the order in which they are supplied. The tie-break on `transaction_id` keeps the
   result deterministic when sequences collide.
3. All amounts are integer cents and are always expressed as positive magnitudes:
   - `payment` increases the running balance by `amount_cents`;
   - `refund` decreases the running balance by `amount_cents`;
   - `fee` decreases the running balance by `amount_cents`.
   A negative balance is allowed.
4. Return a dictionary mapping each `transaction_id` to the balance immediately after
   that transaction was applied. The dictionary may be ordered however you like.
5. Raise `DuplicateTransactionError` if the same `transaction_id` appears more than
   once in the batch.
6. Raise `InvalidTransactionError` when:
   - `transaction_id` is not a non-empty string;
   - `kind` is not one of `payment`, `refund`, `fee`;
   - `amount_cents` is not an integer, or is not strictly positive;
   - `sequence` is not a non-negative integer;
   - `opening_balance_cents` is not an integer.
   Booleans are not valid integers for any of these fields.
7. The input iterable and its elements must not be mutated.

Both exception types already exist in `ledger/errors.py`.

## Examples

```python
transactions = [
    Transaction("pay-2", "payment", 250, 2),
    Transaction("pay-1", "payment", 100, 1),
]
reconcile(transactions, 0) == {"pay-1": 100, "pay-2": 350}

reconcile([Transaction("r-1", "refund", 40, 1)], 500) == {"r-1": 460}
reconcile([Transaction("f-1", "fee", 15, 1)], 500) == {"f-1": 485}
```

## Constraints

- Python 3.10+ standard library only.
- Keep the public import path `from ledger import reconcile` working.
- The result must be identical for every permutation of the same batch.
