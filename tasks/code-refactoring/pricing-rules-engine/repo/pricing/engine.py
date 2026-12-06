"""Cart pricing engine."""

from __future__ import annotations

from typing import Iterable, Mapping

from pricing.models import CartItem, Total

TAX_RATE_BPS = 800


def calculate_total(
    cart: Iterable[CartItem],
    tier: str = "none",
    coupon: Mapping[str, object] | None = None,
) -> Total:
    """Price a cart, applying category, tier, and coupon discounts."""
    items = list(cart)
    subtotal = 0
    for item in items:
        if not isinstance(item.quantity, int) or isinstance(item.quantity, bool):
            raise ValueError("quantity must be an integer")
        if item.quantity <= 0:
            raise ValueError("quantity must be positive")
        if not isinstance(item.unit_price_cents, int) or isinstance(
            item.unit_price_cents, bool
        ):
            raise ValueError("unit_price_cents must be an integer")
        if item.unit_price_cents < 0:
            raise ValueError("unit_price_cents must be non-negative")
        subtotal += item.quantity * item.unit_price_cents

    category_discount = 0
    for item in items:
        amount = item.quantity * item.unit_price_cents
        if item.category == "book":
            if item.quantity > 0:
                if item.unit_price_cents >= 0:
                    category_discount += (amount * 500 + 5000) // 10000
        elif item.category == "food":
            category_discount += (amount * 300 + 5000) // 10000
        elif item.category == "digital":
            category_discount += (amount * 1000 + 5000) // 10000

    if tier == "gold":
        tier_discount = (
            (subtotal - category_discount) * 800 + 5000
        ) // 10000 if subtotal > category_discount else 0
    elif tier == "silver":
        tier_discount = (
            (subtotal - category_discount) * 400 + 5000
        ) // 10000 if subtotal > category_discount else 0
    else:
        tier_discount = 0

    post_tier = subtotal - category_discount - tier_discount
    coupon_discount = 0
    if coupon is not None:
        if coupon["type"] == "percent":
            rate = int(coupon["value"]) * 100
            coupon_discount = (post_tier * rate + 5000) // 10000
        elif coupon["type"] == "fixed":
            coupon_discount = int(coupon["value"])
        else:
            raise ValueError(f"unsupported coupon type: {coupon['type']!r}")

    pre_tax = max(0, post_tier - coupon_discount)
    tax = (pre_tax * TAX_RATE_BPS + 5000) // 10000
    return Total(
        total_cents=pre_tax + tax,
        discount_cents=subtotal - pre_tax,
        tax_cents=tax,
    )
