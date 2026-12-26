"""Customer numbers: two letters for the branch, four digits that count up and a check digit (docs/branches.md)."""
import re

from tradebook import tables

SHAPE = re.compile(r"[A-Z]{2}[0-9]{5}")
WEIGHTS = (7, 3, 1, 7)


def has_shape(ref):
    return SHAPE.fullmatch(ref) is not None


def check_digit(branch, digits):
    """The digit that belongs behind these four digits in this branch."""
    total = sum(int(digit) * weight for digit, weight in zip(digits, WEIGHTS)) + tables.branches()[branch]["number"]
    return str(-total % 10)


def next_ref(store, branch):
    """The first free number after the highest one of a branch."""
    found = tables.branches().get(branch)
    if found is None or not found["open"]:
        raise ValueError(f"{branch} is not an open branch")
    last = max((int(record["ref"][2:6]) for record in store.all() if record["ref"].startswith(branch)), default=0)
    if last >= 9999:
        raise ValueError(f"{branch} has no numbers left")
    digits = f"{last + 1:04d}"
    return branch + digits + check_digit(branch, digits)
