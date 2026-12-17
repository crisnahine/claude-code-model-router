"""Figures for a statement."""
from . import locks, quota, usage


def snapshot(account):
    with locks.both(usage.USAGE_LOCK, quota.QUOTA_LOCK):
        return usage.TOTALS.get(account, 0), quota.USED.get(account, 0)
