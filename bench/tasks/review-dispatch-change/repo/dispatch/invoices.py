"""Invoices for pickups paid by several accounts."""
from . import money


def finalize(total, accounts):
    shares = money.split(total, len(accounts))
    assert sum(shares) == total, "shares must add up to the total"
    return list(zip(accounts, shares))
