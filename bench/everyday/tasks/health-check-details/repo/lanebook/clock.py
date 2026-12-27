"""Times. The app gets a clock: a function without arguments that returns the time now, as a datetime in UTC."""
from datetime import datetime, timedelta, timezone


def system_clock():
    return datetime.now(timezone.utc)


def stamp(at):
    """The form that all our times have for others: 2026-12-07T06:30:00Z."""
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def from_stamp(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _last_sunday(year, month):
    day = datetime(year, month, 31, 1, tzinfo=timezone.utc)
    return day - timedelta(days=(day.weekday() + 1) % 7)


def local(at):
    """The time on the wall in Merrowdale: UTC, and an hour more from the last Sunday of March to that of October."""
    summer = _last_sunday(at.year, 3) <= at < _last_sunday(at.year, 10)
    return (at + timedelta(hours=1) if summer else at).replace(tzinfo=None)


def to_utc(wall):
    """The UTC time for a time on the wall."""
    at = wall.replace(tzinfo=timezone.utc)
    earlier = at - timedelta(hours=1)
    return earlier if local(earlier) == wall else at
