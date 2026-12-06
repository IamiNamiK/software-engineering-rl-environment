# pricing

Cart pricing for the storefront.

```python
from pricing import CartItem, calculate_total

total = calculate_total(
    [CartItem(sku="book-1", category="book", quantity=2, unit_price_cents=1000)],
    tier="gold",
)
```

Discount rates are expressed as integer basis points and rounding is half-up.
