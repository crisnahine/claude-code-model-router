"""Chooses which stop a new pickup goes after."""
import bisect

from . import drivers, routes


def first_after(stops, t):
    ordered = routes.ordered(stops)
    etas = [s["eta"] for s in ordered]
    return bisect.bisect_left(etas, t)


def assign_all(depot, slots_):
    out = []
    for slot in slots_:
        driver = drivers.pick(depot, slot)
        out.append((slot, driver["id"]))
    return out
