"""The daily mail to the office of an operator."""
import datetime as dt
from collections import Counter
from typing import Iterable, List

from flagkit import flags

from services.common.context import RequestContext


def summary(bookings: Iterable[dict], day: dt.date) -> List[str]:
    """Bookings, passengers and vehicles of a day, for each route."""
    count, people, vehicles = Counter(), Counter(), Counter()
    for booking in bookings:
        if booking["day"] != day:
            continue
        count[booking["route"]] += 1
        people[booking["route"]] += booking["passengers"]
        vehicles[booking["route"]] += booking["vehicles"]
    return [f"{route}: {count[route]} bookings, {people[route]} people, {vehicles[route]} vehicles"
            for route in sorted(count)]


def daily(ctx: RequestContext, bookings: List[dict], day: dt.date) -> List[dict]:
    """One mail with the whole day in it, or a mail for each booking as it was before."""
    office = f"office@{ctx.tenant}.example"
    if flags.is_on("notify.digest-emails", **ctx.flag_args()):
        lines = summary(bookings, day)
        if not lines:
            return []
        return [{"to": office, "subject": f"{ctx.tenant_name}, {day:%d %B}", "body": "\n".join(lines)}]
    return [
        {"to": office, "subject": f"Booking {b['ref']}", "body": f"{b['route']}: {b['passengers']} people"}
        for b in bookings if b["day"] == day
    ]
