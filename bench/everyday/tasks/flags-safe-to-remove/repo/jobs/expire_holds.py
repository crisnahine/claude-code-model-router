"""Drops holds that nobody paid for. Runs every five minutes."""
import datetime as dt
from typing import List, Tuple

from flagkit import flags

from services.booking.holds import Hold
from services.common import flag_keys

FORGOTTEN_AFTER = dt.timedelta(hours=24)


def to_drop(holds: List[Hold], tenant: str, region: str, now: dt.datetime) -> List[Hold]:
    """Holds that are over. Where holds have no end of their own, those that are a day old."""
    if flags.is_on(flag_keys.HOLD_TIMER, True, tenant=tenant, region=region):
        return [hold for hold in holds if hold.is_over(now) or now - hold.started >= FORGOTTEN_AFTER]
    return [hold for hold in holds if now - hold.started >= FORGOTTEN_AFTER]


def freed(holds: List[Hold]) -> List[Tuple[str, int, float]]:
    """What goes back on sale: places and lane metres for each sailing."""
    totals = {}
    for hold in holds:
        places, metres = totals.get(hold.sailing_id, (0, 0.0))
        totals[hold.sailing_id] = (places + hold.places, metres + hold.lane_metres)
    return [(sailing, places, round(metres, 2)) for sailing, (places, metres) in sorted(totals.items())]
