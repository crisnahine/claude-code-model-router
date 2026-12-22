"""Lays out the slots of a day for a depot."""
from . import slots

DAY = 24 * 60 * 60 * 1000


def plan(start, window, count):
    return slots.build(start, window, count)


def day_slots(start, window):
    return plan(start, window, DAY // window)
