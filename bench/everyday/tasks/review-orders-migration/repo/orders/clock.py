"""Moments in UTC, and the wall time of the shop that the older columns hold (docs/data-notes.md, "Times")."""
from datetime import date, datetime, time, timedelta, timezone
from typing import Tuple
from zoneinfo import ZoneInfo

SHOP_ZONE = ZoneInfo("Europe/Amsterdam")


class Clock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


def to_wall(moment: datetime) -> datetime:
    """The wall time of a moment, without a zone, as a `timestamp` column holds it."""
    return moment.astimezone(SHOP_ZONE).replace(tzinfo=None)


def from_wall(wall: datetime) -> datetime:
    """The moment in UTC of a wall time. In the hour that comes twice in October it is the first one."""
    return wall.replace(tzinfo=SHOP_ZONE).astimezone(timezone.utc)


def shop_day(day: date) -> Tuple[datetime, datetime]:
    """The first moment of a day in the shop and the first moment of the next one, in UTC."""
    start = datetime.combine(day, time())
    return from_wall(start), from_wall(start + timedelta(days=1))
