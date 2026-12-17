"""Sums units per hour for an account."""
from . import buckets


def per_hour(events, account):
    out = {}
    for e in events:
        if e["account"] == account:
            h = buckets.hour(e["ts"])
            out[h] = out.get(h, 0) + e["units"]
    return out
