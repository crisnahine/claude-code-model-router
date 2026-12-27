"""Amounts are Decimals in pounds inside, and text with two places outside."""
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, List

PENNY = Decimal("0.01")


def rounded(amount: Decimal) -> Decimal:
    return amount.quantize(PENNY, rounding=ROUND_HALF_UP)


def text(amount: Decimal) -> str:
    return f"{rounded(amount):.2f}"


def share(total: Decimal, weights: Iterable[int]) -> List[Decimal]:
    """Spread an amount over weights so that the parts add up to it. The last part takes what rounding leaves."""
    weights = list(weights)
    whole = sum(weights)
    parts = [rounded(total * weight / whole) for weight in weights[:-1]]
    return parts + [total - sum(parts, Decimal("0"))]
