"""Billing cycles run from the 15th of a month to the 14th of the next, both days included."""
import datetime


def _month_start(day, step):
    month = day.month - 1 + step
    return datetime.date(day.year + month // 12, month % 12 + 1, 1)


def bounds(day):
    first = day.replace(day=15) if day.day >= 15 else _month_start(day, -1).replace(day=15)
    end = _month_start(first, 1).replace(day=14)
    return first, end


def days_in_cycle(day):
    first, end = bounds(day)
    return (end - first).days + 1
