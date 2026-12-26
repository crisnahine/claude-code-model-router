"""Amounts are whole pence. This module turns them into text and back."""
import re


def pounds(pence):
    """12345 -> '£123.45', -5 -> '-£0.05', 1234567 -> '£12,345.67'."""
    sign = "-" if pence < 0 else ""
    whole, rest = divmod(abs(pence), 100)
    return f"{sign}£{whole:,}.{rest:02d}"


def pence(text):
    """'£1,234.50' -> 123450. Raises ValueError for anything that isn't an amount with two decimals or none."""
    match = re.fullmatch(r"(-?)£?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d\d))?", text.strip())
    if not match:
        raise ValueError(f"not an amount: {text!r}")
    value = int(match.group(2).replace(",", "")) * 100 + int(match.group(3) or 0)
    return -value if match.group(1) else value


def round_half_up(numerator, denominator):
    """The quotient of two whole numbers, rounded to a whole number, with a half going up."""
    return (2 * numerator + denominator) // (2 * denominator)
