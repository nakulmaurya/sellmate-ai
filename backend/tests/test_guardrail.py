from decimal import Decimal

from core.guardrail import enforce_floor_price, find_price_violations


def test_find_price_violations_detects_below_floor_price() -> None:
    violations = find_price_violations("I can do ₹3,500 today", Decimal("3800"))

    assert violations == [Decimal("3500")]


def test_find_price_violations_ignores_percentages_and_small_numbers() -> None:
    violations = find_price_violations("10% off and order 42", Decimal("3800"))

    assert violations == []


def test_enforce_floor_price_replaces_unsafe_response() -> None:
    response = enforce_floor_price("Final price ₹3,500", Decimal("3800"), "Silk Saree")

    assert response == "I appreciate your interest! The best price I can offer for Silk Saree is ₹3,800. Would you like to proceed at this price?"


def test_enforce_floor_price_keeps_safe_response() -> None:
    response = enforce_floor_price("Final price ₹4,000", Decimal("3800"), "Silk Saree")

    assert response == "Final price ₹4,000"


def test_enforce_floor_price_rounds_decimal_floor_up() -> None:
    response = enforce_floor_price("Final price ₹3,500", Decimal("3800.50"), "Silk Saree")

    assert "₹3,801" in response
