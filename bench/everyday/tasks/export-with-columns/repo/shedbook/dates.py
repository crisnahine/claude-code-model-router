"""Dates as we write them, YYYY-MM-DD, and the days on which the desk is open."""
import datetime

from shedbook.errors import UsageError

OPEN_DAYS = (2, 5)  # Wednesday and Saturday


def parse(text):
    return datetime.date(*map(int, text.split("-"))) if text else None


def from_option(text, option):
    """The date in the value of an option."""
    try:
        return datetime.datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise UsageError(f"{option}: {text!r} is no date, write it as 2026-04-18") from None


def show(day):
    return day.isoformat() if day else ""


def next_open_day(day):
    """The day itself when the desk is open on it, else the next one on which it is."""
    while day.weekday() not in OPEN_DAYS:
        day += datetime.timedelta(days=1)
    return day


def due_date(lent, days):
    """A loan runs for a number of days and ends on a day when someone can bring the item back."""
    return next_open_day(lent + datetime.timedelta(days=days))


def monday_of(day):
    return day - datetime.timedelta(days=day.weekday())
