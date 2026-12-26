"""Messages of the carriers. Each has its own idea of a time, and none of them will change it."""
from datetime import datetime, timedelta, timezone
from fractions import Fraction

from . import clock

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def time_of(message):
    """When it happened. Carriers send `time` as seconds, as milliseconds, or as an ISO text (UTC when it names no zone)."""
    value = message["time"]
    if isinstance(value, str) and not value.replace(".", "", 1).isdigit():
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return clock.nearest(Fraction(((moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)) - EPOCH) // timedelta(microseconds=1), 1000))
    value = Fraction(str(value))
    return clock.nearest(value if value > 10 ** 11 else value * 1000)


def newest(messages):
    """The latest message; of equals the last one."""
    best = None
    for message in messages:
        if best is None or time_of(message) >= time_of(best):
            best = message
    return best
