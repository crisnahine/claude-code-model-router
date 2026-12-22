"""Drivers and who is free."""
from .errors import NoDriver

DRIVERS = []


def free_for(depot, slot):
    return [d for d in DRIVERS if d["depot"] == depot["id"] and slot not in d["busy"]]


def pick(depot, slot):
    free = free_for(depot, slot)
    if not free:
        return None
    return min(free, key=lambda d: len(d["busy"]))
