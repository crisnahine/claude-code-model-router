"""Parties that are too large for the ordinary booking form."""
import datetime as dt
from typing import List, Optional

from flagkit import flags

from services.common.context import RequestContext

GROUP_FROM = 20
QUOTE_DAYS = 14
STEPS = ((20, 5), (40, 8), (75, 12))  # from this many people, percent off


def percent_off(people: int) -> int:
    return max((percent for least, percent in STEPS if people >= least), default=0)


def quote(ctx: RequestContext, people: int, fare_pence: int, sails: dt.date, today: dt.date) -> Optional[dict]:
    """An offer with a price and an end date, or None when the party should ring the office."""
    if people < GROUP_FROM or (sails - today).days < QUOTE_DAYS:
        return None
    if not flags.is_on("booking.group-quotes", fallback=False, **ctx.flag_args()):
        return None
    gross = people * fare_pence
    return {
        "people": people,
        "total_pence": gross - gross * percent_off(people) // 100,
        "valid_until": min(today + dt.timedelta(days=QUOTE_DAYS), sails - dt.timedelta(days=7)).isoformat(),
        "deposit_pence": 2_500 * people,
    }


def split_by_deck(people: int, deck_places: List[int]) -> List[int]:
    """How many of the party go on each deck: fill the largest first, so that the party is on as few as can be."""
    out = [0] * len(deck_places)
    for i in sorted(range(len(deck_places)), key=lambda i: -deck_places[i]):
        out[i] = min(people, deck_places[i])
        people -= out[i]
    if people:
        raise ValueError(f"{people} people more than the ship has places")
    return out
