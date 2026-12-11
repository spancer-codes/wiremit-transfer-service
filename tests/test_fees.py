from decimal import Decimal

import pytest

from app.fees import calculate_fee, calculate_total


@pytest.mark.parametrize(
    "amount, expected",
    [
        ("10.00", "2.00"),
        ("50.00", "2.00"),
        ("66.67", "2.00"),   # 3% = 2.0001, minimum applies anyway
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
    ],
)
def test_brief_cases(amount, expected):
    assert calculate_fee(Decimal(amount)) == Decimal(expected)


def test_minimum_fee_boundary():
    # 3% of 66.66 = 1.9998 -> minimum 2.00; 3% of 70 = 2.10 -> above minimum
    assert calculate_fee(Decimal("66.66")) == Decimal("2.00")
    assert calculate_fee(Decimal("70.00")) == Decimal("2.10")


def test_rounds_half_up_to_cents():
    assert calculate_fee(Decimal("100.50")) == Decimal("3.02")  # 3.015 -> 3.02
    assert calculate_fee(Decimal("333.33")) == Decimal("10.00")  # 9.9999 -> 10.00


def test_accepts_float_and_int_without_float_error():
    assert calculate_fee(66.67) == Decimal("2.00")
    assert calculate_fee(100) == Decimal("3.00")


def test_total_is_amount_plus_fee():
    assert calculate_total(Decimal("100")) == Decimal("103.00")


@pytest.mark.parametrize("bad", [0, -5, "abc", None, float("nan"), Decimal("Infinity")])
def test_rejects_invalid_amounts(bad):
    with pytest.raises(ValueError):
        calculate_fee(bad)
