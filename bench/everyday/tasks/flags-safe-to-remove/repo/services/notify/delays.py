"""Tells travellers that their ship is late."""
import datetime as dt
from typing import Iterable, List, Set

from flagkit import flags

from services.booking.sailings import LATE_AFTER_MINUTES, Sailing
from services.common.context import RequestContext

TEXTS = {
    "en": "{ship} to {destination} is {late} minutes late. Expected departure {time}.",
    "nl": "{ship} naar {destination} heeft {late} minuten vertraging. Verwacht vertrek {time}.",
    "de": "{ship} nach {destination} hat {late} Minuten Verspätung. Voraussichtliche Abfahrt {time}.",
}
STEP_MINUTES = 15


def worth_telling(late: int, told: int) -> bool:
    """The first time from ten minutes on, and after that for each quarter of an hour more."""
    if told == 0:
        return late >= LATE_AFTER_MINUTES
    return late >= told + STEP_MINUTES


def messages(ctx: RequestContext, sailing: Sailing, travellers: Iterable[dict], told: int,
             unsubscribed: Set[str]) -> List[dict]:
    if sailing.cancelled or not flags.is_on("notify.delay-alerts", fallback=True, **ctx.flag_args()):
        return []
    late = sailing.minutes_late()
    if not worth_telling(late, told):
        return []
    out = []
    for person in travellers:
        if person["phone"] in unsubscribed:
            continue
        text = TEXTS.get(person.get("locale", "en"), TEXTS["en"])
        out.append({
            "to": person["phone"],
            "text": text.format(ship=sailing.ship, destination=sailing.destination, late=late,
                                time=f"{sailing.expected:%H:%M}"),
        })
    return out


def quiet_until(messages_sent: int, now: dt.datetime) -> dt.datetime:
    """After three messages about one sailing we wait an hour, whatever the ship does."""
    return now + dt.timedelta(hours=1) if messages_sent >= 3 else now
