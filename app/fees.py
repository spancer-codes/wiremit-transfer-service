"""Fee calculation: 3% of the amount, minimum USD 2.00.

Bugs fixed from the original function:
  1. rate was 0.3 (30%) instead of 0.03 (3%)
  2. `fee == 2` is a comparison, not an assignment, so the minimum was never applied
  3. round(fee) rounded to whole dollars; money needs 2 decimal places
  4. floats are inexact for money; Decimal is used instead
  5. no input validation (negative / non-numeric amounts)
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

FEE_RATE = Decimal("0.03")
MIN_FEE = Decimal("2.00")
CENT = Decimal("0.01")


def to_decimal(value) -> Decimal:
    try:
        # str() first so 66.67 (float) becomes Decimal("66.67"), not 66.6700000000000017...
        d = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("amount must be a number")
    if not d.is_finite():
        raise ValueError("amount must be a finite number")
    return d


def calculate_fee(amount) -> Decimal:
    amt = to_decimal(amount)
    if amt <= 0:
        raise ValueError("amount must be greater than zero")
    fee = (amt * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MIN_FEE)


def calculate_total(amount) -> Decimal:
    amt = to_decimal(amount).quantize(CENT)
    return amt + calculate_fee(amt)
