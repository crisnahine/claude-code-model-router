"""Splits a cycle's price by the day."""
import calendar

from . import cycles


def daily_rate(price_cents, day):
    return price_cents // cycles.days_in_cycle(day)


def used_share(price_cents, start):
    days = calendar.monthrange(start.year, start.month)[1]
    return price_cents // days
