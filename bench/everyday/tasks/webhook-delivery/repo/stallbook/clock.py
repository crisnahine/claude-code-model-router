"""Time comes from here and nowhere else, so that a test can set it.

Moments are aware datetimes in UTC. In the database and in JSON they are text with milliseconds, as
docs/conventions.md says, and that text sorts in the order of time.
"""
from datetime import datetime, timedelta, timezone


def to_text(moment):
    """2026-03-07T06:30:00.000Z. What is finer than a millisecond is cut off, not rounded."""
    utc = moment.astimezone(timezone.utc)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (utc.microsecond // 1000)


def from_text(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


class SystemClock:
    def now(self):
        return datetime.now(timezone.utc)

    def now_text(self):
        return to_text(self.now())


class FixedClock(SystemClock):
    """A clock that stands still until somebody moves it."""

    def __init__(self, text="2026-03-02T08:00:00.000Z"):
        self._now = from_text(text)

    def now(self):
        return self._now

    def set(self, text):
        self._now = from_text(text)

    def advance(self, **amount):
        """advance(minutes=5): the arguments are those of timedelta."""
        self._now += timedelta(**amount)
