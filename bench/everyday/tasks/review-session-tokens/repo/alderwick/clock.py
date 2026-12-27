"""The time (docs/conventions.md). Tests stop it with `stop_at`."""
import datetime as dt

_TEXT = "%Y-%m-%dT%H:%M:%SZ"
_stopped = None


def now():
    return _stopped or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def stop_at(moment):
    """Holds the clock at a moment. None lets it run again."""
    global _stopped
    _stopped = moment


def text(moment=None):
    """A moment, or now, as the database holds it."""
    return (moment or now()).strftime(_TEXT)


def parse(value):
    return dt.datetime.strptime(value, _TEXT).replace(tzinfo=dt.timezone.utc)


def in_days(days, start=None):
    return (start or now()) + dt.timedelta(days=days)


def month_bounds(year, month):
    """The start of a month and of the month after it."""
    start = dt.datetime(year, month, 1, tzinfo=dt.timezone.utc)
    after = dt.datetime(year + month // 12, month % 12 + 1, 1, tzinfo=dt.timezone.utc)
    return start, after
