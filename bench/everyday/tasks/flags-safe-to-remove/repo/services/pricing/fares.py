"""What a crossing costs, before discounts."""
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from typing import Dict, List

from flagkit import flags

from services.common.context import RequestContext

FAMILIES = ("saver", "standard", "flexible")
FAMILY_FACTOR = {"saver": Decimal("0.85"), "standard": Decimal("1"), "flexible": Decimal("1.30")}
AGE_FACTOR = {"infant": Decimal("0"), "child": Decimal("0.5"), "adult": Decimal("1"), "senior": Decimal("0.9")}


@dataclass(frozen=True)
class RouteFare:
    route: str
    adult_pence: int
    metre_pence: int
    season_factor: Decimal = Decimal("1")


def to_pence(ctx: RequestContext, amount: Decimal) -> int:
    """Round half to even, as the bank does. The old way rounded each half up, a penny in our favour every time."""
    if flags.is_on("pricing.fare-rounding", fallback=True, **ctx.flag_args()):
        return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def person_fare(ctx: RequestContext, fare: RouteFare, age_band: str, family: str = "standard") -> int:
    amount = fare.adult_pence * AGE_FACTOR[age_band] * fare.season_factor * FAMILY_FACTOR[family]
    return to_pence(ctx, amount)


def deck_fare(ctx: RequestContext, fare: RouteFare, metres: float) -> int:
    return to_pence(ctx, fare.metre_pence * Decimal(str(metres)) * fare.season_factor)


def offers(ctx: RequestContext, fare: RouteFare, age_bands: List[str], metres: float) -> List[Dict]:
    """The prices for a party on one sailing: one for each fare family, or just the standard one."""
    if flags.is_on("pricing.fare-families", fallback=True, **ctx.flag_args()):
        families = FAMILIES
    else:
        families = ("standard",)
    deck = deck_fare(ctx, fare, metres) if metres else 0
    return [
        {"family": family, "total_pence": sum(person_fare(ctx, fare, band, family) for band in age_bands) + deck}
        for family in families
    ]
