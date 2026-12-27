"""Days, as they stand in the database: text like 2026-11-30."""
import datetime

from stacks.errors import StacksError


def parse(text):
    try:
        day = datetime.date.fromisoformat(text)
    except ValueError:
        raise StacksError(f"not a day: {text} (write it like 2026-11-30)") from None
    return day.isoformat()


def today():
    return datetime.date.today().isoformat()


def plus_days(day, days):
    return (datetime.date.fromisoformat(day) + datetime.timedelta(days=days)).isoformat()


def months_before(day, months):
    """The same day of the month, so many months earlier, or the last of that month if it is shorter."""
    year, month, date = map(int, day.split("-"))
    count = year * 12 + month - 1 - months
    year, month = divmod(count, 12)
    for last in (date, 30, 29, 28):
        if last <= date:
            try:
                return datetime.date(year, month + 1, last).isoformat()
            except ValueError:
                continue


def years_before(day, years):
    return months_before(day, 12 * years)
