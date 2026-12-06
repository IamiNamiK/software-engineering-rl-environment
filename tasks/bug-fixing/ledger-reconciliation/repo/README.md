# ledger

Transaction reconciliation for a small payments service.

```python
from ledger import Transaction, reconcile

reconcile([Transaction("pay-1", "payment", 100, 1)], opening_balance_cents=0)
# {"pay-1": 100}
```

Transaction kinds are `payment`, `refund`, and `fee`. Amounts are integer cents.
