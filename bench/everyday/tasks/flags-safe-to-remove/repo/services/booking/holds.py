"""Keeps places for a visitor who is still filling in the forms."""
import datetime as dt
from dataclasses import dataclass
from typing import Dict, List, Optional

from flagkit import flags

from services.common import flag_keys
from services.common.context import RequestContext

HOLD_MINUTES = 15
LONG_HOLD_MINUTES = 40
LARGE_PARTY = 10


@dataclass
class Hold:
    booking_ref: str
    sailing_id: str
    places: int
    lane_metres: float
    started: dt.datetime
    expires: Optional[dt.datetime] = None

    def is_over(self, now: dt.datetime) -> bool:
        return self.expires is not None and now >= self.expires


def start_hold(ctx: RequestContext, booking_ref: str, sailing_id: str, places: int, lane_metres: float,
               now: dt.datetime) -> Hold:
    """With the timer the visitor sees how long the places are kept. Without it a hold has no end of its own, and
    jobs/expire_holds.py drops it after a day."""
    hold = Hold(booking_ref, sailing_id, places, lane_metres, started=now)
    if flags.is_on(flag_keys.HOLD_TIMER, fallback=True, **ctx.flag_args()):
        minutes = LONG_HOLD_MINUTES if places >= LARGE_PARTY else HOLD_MINUTES
        hold.expires = now + dt.timedelta(minutes=minutes)
    return hold


def held_places(holds: List[Hold], now: dt.datetime) -> Dict[str, int]:
    """Places on hold for each sailing."""
    out: Dict[str, int] = {}
    for hold in holds:
        if not hold.is_over(now):
            out[hold.sailing_id] = out.get(hold.sailing_id, 0) + hold.places
    return out


def seconds_left(hold: Hold, now: dt.datetime) -> Optional[int]:
    """What the countdown in the shop starts from, or None for a hold without an end."""
    if hold.expires is None:
        return None
    return max(0, int((hold.expires - now).total_seconds()))
