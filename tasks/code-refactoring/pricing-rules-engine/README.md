# Refactor a pricing engine into data-driven rules

`pricing.calculate_total` prices a shopping cart. It currently hard-codes every
discount branch inside one deeply nested function, which makes adding a category or a
member tier a code change instead of a data change. The coupon handling also misses the
documented cap.

Refactor the engine and fix the cap. Prices, rounding, and the public API must not
change.

## Pricing rules

All money values are integer cents. Rates are integer basis points (10000 bps = 100%).
Rounding is half-up on integer arithmetic: `(amount * bps + 5000) // 10000`.

1. `subtotal = sum(item.quantity * item.unit_price_cents)`.
2. Category discount, computed **per category group** and then summed:
   `book` 500 bps, `food` 300 bps, `digital` 1000 bps, `other` 0 bps.
3. Member tier discount on `subtotal - category_discount`:
   `none` 0 bps, `silver` 400 bps, `gold` 800 bps.
4. Coupon discount on `subtotal - category_discount - tier_discount`:
   - `{"type": "percent", "value": 10}` means 10 percent;
   - `{"type": "fixed", "value": 500}` means 500 cents;
   - the coupon discount is **capped at 2000 cents**, and can never exceed the
     remaining amount;
   - `None` means no coupon.
5. `pre_tax = max(0, subtotal - category_discount - tier_discount - coupon_discount)`.
6. `tax = round_half_up(pre_tax * 800 bps)` (8%).
7. Return `Total(total_cents=pre_tax + tax, discount_cents=subtotal - pre_tax,
   tax_cents=tax)`.

## Validation

Raise `ValueError` when:

- the cart is not iterable of `pricing.CartItem` values;
- `quantity` is not a positive integer (booleans are not integers);
- `unit_price_cents` is not a non-negative integer;
- `category` is not one of the registered categories;
- `tier` is not one of the registered tiers;
- `coupon` is not `None` or a mapping with a supported `type` and a non-negative
  integer `value` (`percent` values above 100 are invalid).

An empty cart returns `Total(0, 0, 0)` but still validates the tier and coupon.

## Refactoring contract

The hidden suite enforces the structure below in addition to behavior:

1. `pricing.engine.CATEGORY_DISCOUNT_BPS` is a module-level `dict` keyed by the four
   category names with integer basis-point values.
2. `pricing.engine.TIER_DISCOUNT_BPS` is a module-level `dict` keyed by the three tier
   names with integer basis-point values.
3. `pricing.engine.apply_discount_bps(amount_cents, bps)` is public, returns the
   half-up rounded integer discount, and rejects negative amounts or rates outside
   `0..10000`.
4. The registries are read at call time: mutating `CATEGORY_DISCOUNT_BPS` or
   `TIER_DISCOUNT_BPS` must change the result of the next `calculate_total` call.
5. `calculate_total` is at most 30 source lines and contains no more than three levels
   of nested blocks. Delegate the arithmetic to helpers.

Behavioral preservation still requires every existing rule to produce identical
results, so change structure rather than formulas.

## Constraints

- Python 3.10+ standard library only.
- `from pricing import CartItem, Total, calculate_total` must keep working.
- Do not move or rename the public models in `pricing/models.py`.
