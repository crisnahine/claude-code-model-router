"""Billing periods: which days belong to period 1, 2, 3 of an account."""
import calendar
import datetime as dt
from dataclasses import dataclass

from tollbook.errors import BillingError

ONE_DAY = dt.timedelta(days=1)


# interval: months from one period to the next
INTERVALS = {"month": 1, "year": 12}


@dataclass(frozen=True)
class Period:
    """Period `number` of an account, from its `first` day to its `last`, both included."""
    number: int
    first: dt.date
    last: dt.date

    @property
    def length(self) -> int:
        """The number of its days, first and last included (rule 2.4)."""
        return (self.last - self.first).days + 1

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
    months = anchor.year * 12 + anchor.month - 1 + INTERVALS[interval] * (number - 1)
    year, month = divmod(months, 12)
    return dt.date(year, month + 1, min(anchor.day, calendar.monthrange(year, month + 1)[1]))


def period(anchor: dt.date, interval: str, number: int) -> Period:
    first = start_of(anchor, interval, number)
    return Period(number, first, start_of(anchor, interval, number + 1) - ONE_DAY)


def period_on(anchor: dt.date, interval: str, day: dt.date) -> Period:
    """The period that `day` belongs to."""
    if day < anchor:
        raise BillingError(f"{day} is before the account's first day, {anchor}")
    step = INTERVALS.get(interval, 1)
    number = max(1, ((day.year - anchor.year) * 12 + day.month - anchor.month) // step)
    found = period(anchor, interval, number)
    while found.last < day:
        found = period(anchor, interval, found.number + 1)
    return found
