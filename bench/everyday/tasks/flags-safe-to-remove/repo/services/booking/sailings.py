"""Departures as the shop and the port screens show them."""
import datetime as dt
from dataclasses import dataclass
from typing import List, Optional

from flagkit import flags

from services.common.context import RequestContext

LATE_AFTER_MINUTES = 10


@dataclass
class Sailing:
    id: str
    ship: str
    origin: str
    destination: str
    departs: dt.datetime
    expected: Optional[dt.datetime] = None
    cancelled: bool = False

    def minutes_late(self) -> int:
        if self.expected is None:
            return 0
        return max(0, int((self.expected - self.departs).total_seconds() // 60))


def status(ctx: RequestContext, sailing: Sailing) -> dict:
    """One line of the departures board."""
    line = {"id": sailing.id, "ship": sailing.ship, "departs": sailing.departs.strftime("%H:%M"), "state": "on time"}
    if sailing.cancelled:
        line["state"] = "cancelled"
    elif sailing.minutes_late() >= LATE_AFTER_MINUTES:
        line["state"] = f"expected {sailing.expected:%H:%M}"
        # the bell beside the line lets a traveller sign up for messages about this sailing
        line["bell"] = flags.is_on("notify.late-sailing", fallback=False, **ctx.flag_args())
    return line


def board(ctx: RequestContext, sailings: List[Sailing], now: dt.datetime, hours: int = 6) -> List[dict]:
    """The departures of the next hours, soonest first. A late ship stays on the board until it has left."""
    until = now + dt.timedelta(hours=hours)
    shown = [s for s in sailings if (s.expected or s.departs) >= now and s.departs <= until]
    return [status(ctx, s) for s in sorted(shown, key=lambda s: (s.departs, s.id))]
