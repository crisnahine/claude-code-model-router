"""Quotes for a pickup."""
from . import pricing

_CACHE = {}


def _key(origin, dest, weight):
    return (origin, dest, weight)


def quote(origin, dest, weight, vehicle="van"):
    key = _key(origin, dest, weight)
    if key not in _CACHE:
        _CACHE[key] = pricing.price(origin, dest, weight, vehicle)
    return _CACHE[key]
