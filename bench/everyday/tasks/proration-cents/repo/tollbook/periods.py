"""Billing periods: which days belong to period 1, 2, 3 of an account."""
import calendar
import datetime as dt
from dataclasses import dataclass

from tollbook.errors import BillingError

ONE_DAY = dt.timedelta(days=1)


def _days_from_month(start: dt.date) -> int:
    return calendar.monthrange(start.year, start.month)[1]


def _days_from_year(start: dt.date) -> int:
    return 366 if calendar.isleap(start.year) else 365


# interval: (months from one period to the next, days of the period that starts on a day)
INTERVALS = {"month": (1, _days_from_month), "year": (12, _days_from_year)}


@dataclass(frozen=True)
class Period:
    """Period `number` of an account, from its `first` day to its `last`, both included."""
    number: int
    first: dt.date
    last: dt.date
    length: int

    def __contains__(self, day: dt.date) -> bool:
        return self.first <= day <= self.last

    def days_from(self, day: dt.date) -> int:
        """How many days of the period are left on the morning of `day`, that day included."""
        return (self.last - day).days + 1


def start_of(anchor: dt.date, interval: str, number: int) -> dt.date:
    """The first day of period `number`: the anchor's day number, or the month's last day where there's no such day."""
    if interval not in INTERVALS:
        raise BillingError(f"no such billing interval: {interval!r}")
    if number < 1:
        raise BillingError(f"periods count from 1, not {number}")
    months = anchor.year * 12 + anchor.month - 1 + INTERVALS[interval][0] * (number - 1)
    year, month = divmod(months, 12)
    return dt.date(year, month + 1, min(anchor.day, calendar.monthrange(year, month + 1)[1]))


def period(anchor: dt.date, interval: str, number: int) -> Period:
    first = start_of(anchor, interval, number)
    last = start_of(anchor, interval, number + 1) - ONE_DAY
    return Period(number, first, last, INTERVALS[interval][1](first))


def period_on(anchor: dt.date, interval: str, day: dt.date) -> Period:
    """The period that `day` belongs to."""
    if day < anchor:
        raise BillingError(f"{day} is before the account's first day, {anchor}")
    step = INTERVALS[interval][0] if interval in INTERVALS else 1
    number = max(1, ((day.year - anchor.year) * 12 + day.month - anchor.month) // step)
    found = period(anchor, interval, number)
    while found.last < day:
        found = period(anchor, interval, found.number + 1)
    return found
