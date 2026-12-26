"""The waiting list of a sailing that is sold out."""
import datetime as dt
from dataclasses import dataclass
from typing import List, Optional

from flagkit import flags

from services.common import flag_keys
from services.common.context import RequestContext
from services.common.gate import gated


@dataclass
class Waiting:
    booking_ref: str
    email: str
    places: int
    lane_metres: float
    joined: dt.datetime
    offered: Optional[dt.datetime] = None


def join_by_mail(ctx: RequestContext, sailing_id: str, waiting: Waiting, queue: List[Waiting]) -> dict:
    """The old way: a mail to the office of the operator, who keeps a list on paper."""
    return {
        "to": f"bookings@{ctx.tenant}.example",
        "subject": f"Waiting list {sailing_id}: {waiting.booking_ref}",
        "body": f"{waiting.places} places, {waiting.lane_metres:.1f} m of deck, reach them at {waiting.email}.",
    }


@gated(flag_keys.WAITLIST_V2, fallback=True, otherwise=join_by_mail)
def join(ctx: RequestContext, sailing_id: str, waiting: Waiting, queue: List[Waiting]) -> dict:
    """Put a party at the end of the queue, once."""
    for position, other in enumerate(queue, 1):
        if other.booking_ref == waiting.booking_ref:
            return {"sailing": sailing_id, "position": position}
    queue.append(waiting)
    return {"sailing": sailing_id, "position": len(queue)}


def next_offers(ctx: RequestContext, queue: List[Waiting], free_places: int, free_metres: float) -> List[Waiting]:
    """Who gets the places that came free. With autofill every party that fits is taken, in the order they joined, so
    a small party can pass a large one that doesn't fit. Without it only the head of the queue is looked at."""
    autofill = flags.is_on(
        flag_keys.WAITLIST_AUTOFILL,
        fallback=True,
        **ctx.flag_args(),
    )
    offers = []
    for party in queue:
        if party.offered is not None:
            continue
        if party.places <= free_places and party.lane_metres <= free_metres:
            offers.append(party)
            free_places -= party.places
            free_metres -= party.lane_metres
        elif not autofill:
            break
    return offers if autofill else offers[:1]
