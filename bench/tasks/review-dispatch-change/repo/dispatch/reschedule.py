"""Moves a pickup to another slot."""
from . import drivers


def move(depot, slot):
    driver = drivers.pick(depot, slot)
    if driver is None:
        return None
    return driver["id"], slot
