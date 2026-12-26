"""When the houses are open. All three keep the same hours."""
import datetime as dt

WEEKDAY = (dt.time(7), dt.time(21))
SATURDAY = (dt.time(9), dt.time(17))

# Public holidays and the days on which we paint.
CLOSED = {
    dt.date(2026, 12, 24),
    dt.date(2026, 12, 25),
    dt.date(2026, 12, 26),
    dt.date(2026, 12, 31),
    dt.date(2027, 1, 1),
    dt.date(2027, 3, 25),
    dt.date(2027, 3, 26),
    dt.date(2027, 3, 29),
}


def hours_of(day):
    """(opens, closes), or None on a day on which we are closed."""
    if day in CLOSED or day.weekday() == 6:
        return None
    return SATURDAY if day.weekday() == 5 else WEEKDAY


def is_open(starts_at, ends_at):
    """Whether a time within one day lies in the hours of that day."""
    hours = hours_of(starts_at.date())
    return hours is not None and hours[0] <= starts_at.time() and ends_at.time() <= hours[1]
