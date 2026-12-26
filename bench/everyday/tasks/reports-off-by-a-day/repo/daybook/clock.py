"""Moments and trading days (docs/trading-day.md). A moment is a datetime in UTC."""
from datetime import date, datetime, timedelta, timezone

from .errors import DaybookError

UTC = timezone.utc


def bounds(branch, day: date):
    """The start and the end of a trading day in UTC. The end is not in the day."""
    start = datetime.combine(day, branch.start_time(day), tzinfo=branch.zone).astimezone(UTC)
    return start, start + timedelta(days=1)


def day_of(branch, moment: datetime) -> date:
    """The trading day that is running at a moment."""
    at = branch.start_time(moment.astimezone(branch.zone).date())
    since_start = timedelta(hours=at.hour, minutes=at.minute)
    return (moment - since_start).astimezone(branch.zone).date()


def dates_between(start: datetime, end: datetime) -> list:
    """The calendar dates of the files to read for the time from start to end, in the zone of start."""
    return [start.date() + timedelta(days=n) for n in range((end - start).days + 1)]


def days_from(first: date, count: int) -> list:
    return [first + timedelta(days=n) for n in range(count)]


def days_of_month(year: int, month: int) -> list:
    first = date(year, month, 1)
    following = date(year + month // 12, month % 12 + 1, 1)
    return days_from(first, (following - first).days)


def parse_moment(text: str) -> datetime:
    """2026-10-24T17:20:41Z as a datetime."""
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        raise DaybookError(f"not a moment in UTC, such as 2026-10-24T17:20:41Z: {text!r}") from None


def format_moment(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise DaybookError(f"not a date, such as 2026-10-24: {text!r}") from None


def local_text(branch, moment: datetime) -> str:
    """The branch's date and time at a moment, for tables that people read."""
    return moment.astimezone(branch.zone).strftime("%d %b %H:%M:%S")
