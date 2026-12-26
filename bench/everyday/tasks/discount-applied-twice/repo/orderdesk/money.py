"""Amounts in whole cents. This is the only place that rounds."""
import re

from .errors import DeskError

AMOUNT = re.compile(r"([0-9]{1,6})(?:\.([0-9]{2}))?")


def parse(text):
    """The cents of an amount like 12 or 12.50."""
    found = AMOUNT.fullmatch(text)
    if not found:
        raise DeskError(f"{text!r} is not an amount like 12.50")
    return int(found[1]) * 100 + int(found[2] or 0)


def show(cents):
    """12.50 for 1250."""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02}"


def share(cents, percent):
    """So many per cent of an amount, half a cent rounded up."""
    return (cents * percent + 50) // 100


def less(cents, percent):
    """The amount with so many per cent taken off, half a cent rounded up."""
    return share(cents, 100 - percent)
