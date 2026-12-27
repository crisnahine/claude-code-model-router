"""Amounts in whole cents."""
from decimal import ROUND_HALF_UP, Decimal


def percent(cents, rate):
    """`rate` percent of an amount, to the nearest cent, half a cent up. The rate is a string or a Decimal: "12.25"."""
    if isinstance(rate, float):
        raise TypeError("a percentage is a string or a Decimal, not a float")
    return int((Decimal(cents) * Decimal(rate) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def euros(cents):
    """1234 as "12.34"."""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def from_euros(text):
    """"12.34" as 1234. An amount with a fraction of a cent is an error, not something to round."""
    cents = Decimal(text) * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"{text} isn't a whole number of cents")
    return int(cents)
