"""Amounts are whole numbers of the smallest coin: pence, cents or øre. Rates of exchange are Decimal."""
from decimal import ROUND_HALF_UP, Decimal

HOME = "GBP"
SIGNS = {"GBP": "£", "EUR": "€", "DKK": "kr "}


def whole(amount):
    """A Decimal rounded to a whole number, halves away from zero."""
    return int(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def convert(pence, rate):
    """An amount in pence in the currency that `rate` is for."""
    return whole(Decimal(pence) * Decimal(rate))


def share(amount, percent):
    return whole(Decimal(amount) * Decimal(percent) / 100)


def text(amount, currency=HOME):
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    return f"{sign}{SIGNS[currency]}{amount // 100:,}.{amount % 100:02d}"
