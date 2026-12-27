"""Moments and trading days (docs/trading-day.md). A moment is a datetime in UTC."""
from datetime import date, datetime, timedelta, timezone

from .errors import DaybookError

UTC = timezone.utc


def start_of(branch, day: date) -> datetime:
    """The first moment of this date at which the branch's clock shows the start time or a later one."""
    shown = datetime.combine(day, branch.start_time(day))
    moment = shown.replace(tzinfo=branch.zone).astimezone(UTC)
    minute = timedelta(minutes=1)
    # A time that the clock skips comes out later than the change: go back to the change.
    while (moment - minute).astimezone(branch.zone).replace(tzinfo=None) >= shown:
        moment -= minute
    return moment


def bounds(branch, day: date):
    """The start and the end of a trading day in UTC. The end is not in the day."""
    return start_of(branch, day), start_of(branch, day + timedelta(days=1))


def day_of(branch, moment: datetime) -> date:
    """The trading day that is running at a moment."""
    day = moment.astimezone(branch.zone).date()
    return day if moment >= start_of(branch, day) else day - timedelta(days=1)


def dates_between(start: datetime, end: datetime) -> list:
    """The calendar dates of the files to read for the time from start to end, in the zone of start."""
    return [start.date() + timedelta(days=n) for n in range((end.date() - start.date()).days + 1)]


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
