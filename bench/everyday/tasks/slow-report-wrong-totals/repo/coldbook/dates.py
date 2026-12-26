"""Days and months as ISO text, as the store keeps them: "2026-11-03" and "2026-11". Text of that form sorts by date."""
import datetime
import re

OPEN = "9999-12-31"  # what a stay has as `left` while the pallet is still in


def parse(day):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise ValueError(f"not a day: {day!r}")
    return datetime.date.fromisoformat(day)


def add(day, count):
    """The day that many days later, or earlier for a negative count."""
    return (parse(day) + datetime.timedelta(days=count)).isoformat()


def bounds(month):
    """The first and the last day of a month."""
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise ValueError(f"not a month: {month!r}")
    first = datetime.date.fromisoformat(month + "-01")
    after = (first + datetime.timedelta(days=31)).replace(day=1)
    return first.isoformat(), (after - datetime.timedelta(days=1)).isoformat()


def days(first, last):
    """Every day from first to last, both included."""
    start, stop = parse(first), parse(last)
    return [(start + datetime.timedelta(days=n)).isoformat() for n in range((stop - start).days + 1)]


def month_of(day):
    return day[:7]


def spoken(day):
    """3 November 2026, for a page that a person reads."""
    date = parse(day)
    return f"{date.day} {date:%B} {date.year}"


def month_name(month):
    first, _ = bounds(month)
    return f"{parse(first):%B} {first[:4]}"
