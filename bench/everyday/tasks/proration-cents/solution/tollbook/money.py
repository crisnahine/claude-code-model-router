"""Money is a whole number of cents, always an int. No float ever holds an amount (docs/decisions/0001)."""
from typing import Dict, List, Sequence

SYMBOLS: Dict[str, str] = {"USD": "$", "EUR": "\u20ac", "GBP": "\u00a3"}


def divide(cents: int, by: int) -> int:
    """`cents` / `by`, rounded to a whole number of cents."""
    if by <= 0:
        raise ValueError("divide by a positive number")
    size = (2 * abs(cents) + by) // (2 * by)  # half a cent goes away from zero, rule 5.4
    return -size if cents < 0 else size


def split(total: int, weights: Sequence[int]) -> List[int]:
    """`total` shared out by `weights` so that the parts add up to it. The cents left over go to the largest
    remainders, and between equal ones to the earlier part."""
    whole = sum(weights)
    if whole <= 0 or min(weights) < 0:
        raise ValueError("weights must not be negative, and one must be more than 0")
    sign, size = (-1, -total) if total < 0 else (1, total)
    parts = [size * w // whole for w in weights]
    left = size - sum(parts)
    by_remainder = sorted(range(len(weights)), key=lambda i: (-(size * weights[i] % whole), i))
    for i in by_remainder[:left]:
        parts[i] += 1
    return [sign * p for p in parts]


def show(cents: int, currency: str) -> str:
    """An amount as our invoices print it: -$1,234.50."""
    sign = "-" if cents < 0 else ""
    units, rest = divmod(abs(cents), 100)
    return f"{sign}{SYMBOLS.get(currency, currency + ' ')}{units:,}.{rest:02d}"


def plain(cents: int) -> str:
    """An amount as the ledger export wants it: 1234.50, with a point and no thousands mark."""
    sign = "-" if cents < 0 else ""
    units, rest = divmod(abs(cents), 100)
    return f"{sign}{units}.{rest:02d}"
