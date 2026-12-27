"""Orders from both sources, for a stretch of time."""
from datetime import date, datetime

from . import clock, tills, web


def between(data, branch, start: datetime, end: datetime) -> list:
    """A branch's orders from start up to end, by time and then by number."""
    found = web.read(data, branch, start, end) + tills.read(data, branch, start, end)
    return sorted((o for o in found if start <= o.placed_at < end), key=lambda o: (o.placed_at, o.number))


def of_days(data, branch, first: date, last: date) -> list:
    """A branch's orders of the trading days from first to last, both included."""
    return between(data, branch, clock.bounds(branch, first)[0], clock.bounds(branch, last)[1])
