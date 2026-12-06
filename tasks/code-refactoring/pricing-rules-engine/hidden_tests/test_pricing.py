"""Hidden grading suite for the pricing engine refactor."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import pricing.engine as engine_module
from pricing import CartItem, Total, calculate_total


def item(category: str, quantity: int, unit_price_cents: int, sku: str = "sku") -> CartItem:
    return CartItem(
        sku=sku,
        category=category,
        quantity=quantity,
        unit_price_cents=unit_price_cents,
    )


# --------------------------------------------------------------------- behavior


def test_empty_cart() -> None:
    assert calculate_total([]) == Total(total_cents=0, discount_cents=0, tax_cents=0)


def test_book_with_gold_tier() -> None:
    total = calculate_total([item("book", 2, 1000)], tier="gold")
    assert total == Total(total_cents=1888, discount_cents=252, tax_cents=140)


def test_digital_category_rounds_half_up() -> None:
    total = calculate_total([item("digital", 1, 1999)])
    assert total == Total(total_cents=1943, discount_cents=200, tax_cents=144)


def test_silver_tier_applies_after_category_discount() -> None:
    total = calculate_total([item("food", 1, 1000)], tier="silver")
    assert total == Total(total_cents=1005, discount_cents=69, tax_cents=74)


def test_other_category_has_no_discount() -> None:
    total = calculate_total([item("other", 1, 10000)])
    assert total == Total(total_cents=10800, discount_cents=0, tax_cents=800)


def test_percent_coupon_stacks_after_tier() -> None:
    total = calculate_total(
        [item("book", 2, 1000)],
        tier="gold",
        coupon={"type": "percent", "value": 10},
    )
    assert total == Total(total_cents=1699, discount_cents=427, tax_cents=126)


def test_fixed_coupon_is_capped() -> None:
    total = calculate_total(
        [item("other", 1, 100000)],
        coupon={"type": "fixed", "value": 5000},
    )
    assert total == Total(total_cents=105840, discount_cents=2000, tax_cents=7840)


def test_coupon_cannot_exceed_remaining_amount() -> None:
    total = calculate_total(
        [item("other", 1, 100)],
        coupon={"type": "fixed", "value": 500},
    )
    assert total == Total(total_cents=0, discount_cents=100, tax_cents=0)


def test_category_discount_is_grouped_per_category() -> None:
    cart = [
        item("book", 1, 150, sku="book-a"),
        item("book", 1, 150, sku="book-b"),
    ]
    total = calculate_total(cart)
    assert total.discount_cents == 15
    assert total == Total(total_cents=308, discount_cents=15, tax_cents=23)


def test_mixed_categories_round_independently() -> None:
    cart = [
        item("book", 1, 199, sku="b"),
        item("food", 1, 199, sku="f"),
        item("digital", 1, 199, sku="d"),
    ]
    total = calculate_total(cart)
    assert total == Total(total_cents=606, discount_cents=36, tax_cents=45)


def test_empty_cart_still_validates_tier() -> None:
    with pytest.raises(ValueError):
        calculate_total([], tier="platinum")


def test_empty_cart_ignores_coupon_value_only_when_valid() -> None:
    assert calculate_total([], coupon={"type": "fixed", "value": 100}) == Total(0, 0, 0)
    with pytest.raises(ValueError):
        calculate_total([], coupon={"type": "percent", "value": 101})


# ------------------------------------------------------------------- validation


@pytest.mark.parametrize("quantity", [0, -1, True, 1.5, "2"])
def test_invalid_quantity_is_rejected(quantity: object) -> None:
    with pytest.raises(ValueError):
        calculate_total([item("book", quantity, 100)])  # type: ignore[arg-type]


@pytest.mark.parametrize("price", [-1, 1.5, True, "100"])
def test_invalid_price_is_rejected(price: object) -> None:
    with pytest.raises(ValueError):
        calculate_total([item("book", 1, price)])  # type: ignore[arg-type]


def test_unknown_category_is_rejected() -> None:
    with pytest.raises(ValueError):
        calculate_total([item("toys", 1, 1000)])


def test_unknown_tier_is_rejected() -> None:
    with pytest.raises(ValueError):
        calculate_total([item("book", 1, 1000)], tier="platinum")


def test_non_cart_item_is_rejected() -> None:
    with pytest.raises(ValueError):
        calculate_total([{"category": "book", "quantity": 1}])  # type: ignore[list-item]


@pytest.mark.parametrize(
    "coupon",
    [
        "10%",
        {"type": "bogus", "value": 10},
        {"type": "fixed", "value": -1},
        {"type": "fixed", "value": True},
        {"type": "percent", "value": 101},
        {"value": 10},
    ],
)
def test_invalid_coupons_are_rejected(coupon: object) -> None:
    with pytest.raises(ValueError):
        calculate_total([item("book", 1, 1000)], coupon=coupon)  # type: ignore[arg-type]


# ------------------------------------------------------------------ structure


def test_category_registry_is_data_driven(monkeypatch: pytest.MonkeyPatch) -> None:
    rates = getattr(engine_module, "CATEGORY_DISCOUNT_BPS", None)
    assert isinstance(rates, dict)
    assert {"book", "food", "digital", "other"} <= set(rates)
    monkeypatch.setitem(rates, "food", 2000)
    total = calculate_total([item("food", 1, 1000)])
    assert total.discount_cents == 200
    assert total == Total(total_cents=864, discount_cents=200, tax_cents=64)


def test_tier_registry_is_data_driven(monkeypatch: pytest.MonkeyPatch) -> None:
    rates = getattr(engine_module, "TIER_DISCOUNT_BPS", None)
    assert isinstance(rates, dict)
    assert {"none", "silver", "gold"} <= set(rates)
    monkeypatch.setitem(rates, "silver", 5000)
    total = calculate_total([item("food", 1, 1000)], tier="silver")
    assert total.discount_cents == 515
    assert total == Total(total_cents=524, discount_cents=515, tax_cents=39)


def test_public_rounding_helper() -> None:
    helper = getattr(engine_module, "apply_discount_bps", None)
    assert callable(helper)
    assert helper(199, 300) == 6
    assert helper(100, 500) == 5
    assert helper(49, 1000) == 5
    assert helper(0, 10000) == 0
    for amount, rate in ((-1, 100), (100, -1), (100, 10001), (True, 100)):
        with pytest.raises(ValueError):
            helper(amount, rate)


def test_calculate_total_is_compact_and_shallow() -> None:
    source = Path(engine_module.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "calculate_total"
    ]
    assert len(functions) == 1, "calculate_total must be defined exactly once"
    node = functions[0]
    assert node.end_lineno is not None and node.lineno is not None
    length = node.end_lineno - node.lineno + 1
    assert length <= 30, f"calculate_total spans {length} lines; limit is 30"
    assert _nesting_depth(node) <= 3, "calculate_total nests blocks too deeply"


_BLOCK_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)


def _nesting_depth(node: ast.AST, depth: int = 0) -> int:
    deepest = depth
    for child in ast.iter_child_nodes(node):
        step = 1 if isinstance(child, _BLOCK_NODES) else 0
        deepest = max(deepest, _nesting_depth(child, depth + step))
    return deepest
