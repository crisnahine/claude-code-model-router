"""Price of a plan for a number of seats, kept until the plan's price changes."""
from . import plans

_CACHE = {}


def price_for(plan, seats):
    key = (plan, seats)
    if key not in _CACHE:
        _CACHE[key] = plans.PLANS[plan] * seats
    return _CACHE[key]


def drop(plan):
    for key in [k for k in _CACHE if k[0] == plan]:
        del _CACHE[key]
