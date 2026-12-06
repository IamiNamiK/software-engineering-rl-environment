"""Pricing data structures."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CartItem:
    """One line item in a cart."""

    sku: str
    category: str
    quantity: int
    unit_price_cents: int


@dataclass(frozen=True, slots=True)
class Total:
    """The priced result of a cart."""

    total_cents: int
    discount_cents: int
    tax_cents: int
