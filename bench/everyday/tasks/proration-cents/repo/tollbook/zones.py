"""Moments and days. The journal writes moments in UTC; the billing rules speak of days in the account's time zone."""
import datetime as dt
from typing import List, Sequence
from zoneinfo import ZoneInfo

from tollbook.errors import JournalError

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError):
        raise JournalError(f"no such time zone: {name!r}") from None


def moment(text: str) -> dt.datetime:
    """A journal's "2026-03-09T14:05:00Z" as an aware datetime."""
    try:
        return dt.datetime.strptime(text, FORMAT).replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        raise JournalError(f"not a UTC moment: {text!r}") from None


def wall_clock(moments: Sequence[dt.datetime], name: str) -> List[dt.datetime]:
    """What the clocks in the zone showed at each of an account's moments, without a time zone, in the same order."""
    if not moments:
        return []
    offset = moments[0].astimezone(zone(name)).utcoffset()
    return [(m + offset).replace(tzinfo=None) for m in moments]


def days(moments: Sequence[dt.datetime], name: str) -> List[dt.date]:
    """The day it was in the zone at each of an account's moments, in the same order."""
    return [w.date() for w in wall_clock(moments, name)]
