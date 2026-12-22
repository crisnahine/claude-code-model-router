"""Pickup windows in a customer's local time."""
from . import customers

DAY_MS = 24 * 60 * 60 * 1000


def local_day_start(customer, utc_ms):
    local = utc_ms + customers.tz_offset(customer) * 60 * 1000
    return local - local % DAY_MS
