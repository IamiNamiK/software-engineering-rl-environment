"""Reference solution: table-driven cart pricing."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from pricing.models import CartItem, Total

CATEGORY_DISCOUNT_BPS: dict[str, int] = {
    "book": 500,
    "food": 300,
    "digital": 1000,
    "other": 0,
}
TIER_DISCOUNT_BPS: dict[str, int] = {"none": 0, "silver": 400, "gold": 800}
TAX_RATE_BPS = 800
COUPON_DISCOUNT_CAP_CENTS = 2000


def apply_discount_bps(amount_cents: int, bps: int) -> int:
    """Apply a basis-point rate with half-up integer rounding."""
    if isinstance(amount_cents, bool) or not isinstance(amount_cents, int):
        raise ValueError("amount_cents must be an integer")
    if amount_cents < 0:
        raise ValueError("amount_cents must be non-negative")
    if isinstance(bps, bool) or not isinstance(bps, int):
        raise ValueError("bps must be an integer")
    if not 0 <= bps <= 10000:
        raise ValueError("bps must be between 0 and 10000")
    return (amount_cents * bps + 5000) // 10000


def _validate_item(item: CartItem) -> None:
    if not isinstance(item, CartItem):
        raise ValueError(f"cart items must be CartItem instances, got {type(item).__name__}")
    if not isinstance(item.category, str) or not item.category:
        raise ValueError("category must be a non-empty string")
    if isinstance(item.quantity, bool) or not isinstance(item.quantity, int):
        raise ValueError("quantity must be an integer")
    if item.quantity <= 0:
        raise ValueError("quantity must be positive")
    if isinstance(item.unit_price_cents, bool) or not isinstance(item.unit_price_cents, int):
        raise ValueError("unit_price_cents must be an integer")
    if item.unit_price_cents < 0:
        raise ValueError("unit_price_cents must be non-negative")


def _subtotal(items: list[CartItem]) -> int:
    subtotal = 0
    for item in items:
        _validate_item(item)
        subtotal += item.quantity * item.unit_price_cents
    return subtotal


def _category_discount(items: list[CartItem]) -> int:
    grouped: dict[str, int] = {}
    for item in items:
        amount = item.quantity * item.unit_price_cents
        grouped[item.category] = grouped.get(item.category, 0) + amount
    total = 0
    for category, amount in grouped.items():
        rate = CATEGORY_DISCOUNT_BPS.get(category)
        if rate is None:
            raise ValueError(f"unsupported category: {category!r}")
        total += apply_discount_bps(amount, rate)
    return total


def _tier_discount(amount_cents: int, tier: str) -> int:
    rate = TIER_DISCOUNT_BPS.get(tier)
    if rate is None:
        raise ValueError(f"unsupported member tier: {tier!r}")
    return apply_discount_bps(max(0, amount_cents), rate)


def _coupon_discount(amount_cents: int, coupon: Mapping[str, object] | None) -> int:
    if coupon is None:
        return 0
    if not isinstance(coupon, Mapping):
        raise ValueError("coupon must be a mapping")
    kind = coupon.get("type")
    value = coupon.get("value")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("coupon value must be a non-negative integer")
    if kind == "percent":
        if value > 100:
            raise ValueError("percent coupon cannot exceed 100")
        discount = apply_discount_bps(max(0, amount_cents), value * 100)
    elif kind == "fixed":
        discount = value
    else:
        raise ValueError(f"unsupported coupon type: {kind!r}")
    return min(discount, COUPON_DISCOUNT_CAP_CENTS, max(0, amount_cents))


def calculate_total(
    cart: Iterable[CartItem],
    tier: str = "none",
    coupon: Mapping[str, object] | None = None,
) -> Total:
    """Price a cart with category, tier, and capped coupon discounts."""
    items = list(cart)
    subtotal = _subtotal(items)
    category_discount = _category_discount(items)
    tier_discount = _tier_discount(subtotal - category_discount, tier)
    coupon_discount = _coupon_discount(
        subtotal - category_discount - tier_discount, coupon
    )
    pre_tax = max(0, subtotal - category_discount - tier_discount - coupon_discount)
    tax = apply_discount_bps(pre_tax, TAX_RATE_BPS)
    return Total(
        total_cents=pre_tax + tax,
        discount_cents=subtotal - pre_tax,
        tax_cents=tax,
    )
