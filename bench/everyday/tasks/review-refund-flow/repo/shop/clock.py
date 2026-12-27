"""The time, in UTC, and how the database holds it. Tests set it with `freeze`."""
import datetime as dt

_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_frozen = None


def now():
    return _frozen or dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def freeze(moment):
    """Makes `now` return this moment until it is called with None."""
    global _frozen
    _frozen = moment


def to_text(moment):
    return moment.astimezone(dt.timezone.utc).strftime(_FORMAT)


def from_text(text):
    return dt.datetime.strptime(text, _FORMAT).replace(tzinfo=dt.timezone.utc) if text else None


def day_bounds(day):
    """The first second of a day and of the day after it, as the database holds them."""
    start = dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc)
    return to_text(start), to_text(start + dt.timedelta(days=1))
