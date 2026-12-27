"""Amounts are whole numbers everywhere: a reading in thousandths, a unit price in ten-thousandths of a euro, money in cents."""
import re
from decimal import ROUND_HALF_UP, Decimal


def parse(text, places, mark="."):
    """`12.5` with three places is 12500. ValueError for a sign, a group separator or too many places."""
    if not re.fullmatch(rf"[0-9]{{1,9}}(?:{re.escape(mark)}[0-9]{{1,{places}}})?", text):
        raise ValueError(f"{text!r} isn't an amount with up to {places} places after the {'comma' if mark == ',' else 'point'}")
    whole, _, rest = text.partition(mark)
    return int(whole) * 10 ** places + int(rest.ljust(places, "0"))


def show(amount, places):
    sign, amount = ("-", -amount) if amount < 0 else ("", amount)
    return f"{sign}{amount // 10 ** places}.{amount % 10 ** places:0{places}d}"


def cost(used, unit_price):
    """Cents for a use in thousandths at a price in ten-thousandths of a euro, rounded half up."""
    return int((Decimal(used) * unit_price / 100_000).quantize(Decimal(1), ROUND_HALF_UP))
