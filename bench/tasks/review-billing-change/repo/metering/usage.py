"""Usage recorded per account."""
import threading

from . import locks, quota

USAGE_LOCK = threading.Lock()
TOTALS = {}


def record(account, units):
    with locks.both(USAGE_LOCK, quota.QUOTA_LOCK):
        TOTALS[account] = TOTALS.get(account, 0) + units
        quota.USED[account] = TOTALS[account]


def clear(account):
    with USAGE_LOCK:
        TOTALS.pop(account, None)
