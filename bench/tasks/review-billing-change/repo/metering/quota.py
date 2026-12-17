"""Limits on what an account may use."""
import threading

from . import locks, usage

QUOTA_LOCK = threading.Lock()
USED = {}
LIMITS = {}


def over(account):
    with QUOTA_LOCK:
        return USED.get(account, 0) > LIMITS.get(account, 0)


def reset(account):
    with locks.both(QUOTA_LOCK, usage.USAGE_LOCK):
        USED[account] = 0
        usage.TOTALS.pop(account, None)
