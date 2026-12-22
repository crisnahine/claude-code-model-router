"""The last time of day a pickup can be asked for."""
from . import config, customers, windows


def past_cutoff(customer, utc_ms):
    local = utc_ms + customers.offset_ms(customer)
    hour = (local % windows.DAY_MS) // (60 * 60 * 1000)
    return hour >= config.CUTOFF_HOUR
