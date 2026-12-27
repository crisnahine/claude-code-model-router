"""How invoice lines are rounded, so that they add up to what was paid."""
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from typing import List

from flagkit import flags


def line_total(quantity: int, unit: Decimal, tenant: str) -> Decimal:
    """Has to round the way the fare did, or an invoice is a penny off its booking."""
    mode = ROUND_HALF_EVEN if flags.is_on("pricing.round-half-even", fallback=True, tenant=tenant) else ROUND_HALF_UP
    return (quantity * unit).quantize(Decimal("0.01"), rounding=mode)


def spread(total: Decimal, weights: List[int]) -> List[Decimal]:
    """Share a total over lines by weight. The pennies left over go to the first lines, one each."""
    whole = sum(weights)
    if not whole:
        raise ValueError("nothing to share it over")
    pence = int(total * 100)
    shares = [pence * w // whole for w in weights]
    for i in range(pence - sum(shares)):
        shares[i] += 1
    return [Decimal(s) / 100 for s in shares]
