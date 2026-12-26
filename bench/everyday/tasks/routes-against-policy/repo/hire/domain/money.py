"""Amounts are strings in records and Decimals while we count."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from hire.http import BadRequest

CENT = Decimal("0.01")


def to_cents(amount):
    return Decimal(amount).quantize(CENT, ROUND_HALF_UP)


def text(amount):
    return str(to_cents(amount))


def parse(value, name="amount"):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise BadRequest(f"{name} isn't an amount", field=name) from None
    if not amount.is_finite() or amount <= 0:
        raise BadRequest(f"{name} must be more than nothing", field=name)
    return to_cents(amount)
