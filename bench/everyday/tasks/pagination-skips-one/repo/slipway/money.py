"""Money is a whole number of cents."""
import re

RATE = 6840  # an hour in the shed
VAT = 21


def parse(text):
    """`12.50` is 1250. ValueError for anything that isn't an amount with a point and two places."""
    if not re.fullmatch(r"[0-9]{1,7}\.[0-9]{2}", text):
        raise ValueError(f"{text!r} isn't an amount like 12.50")
    return int(text.replace(".", ""))


def show(cents):
    if cents is None:
        return ""
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def with_vat(cents):
    """Half a cent goes up."""
    return (cents * (100 + VAT) + 50) // 100
