"""Prepaid credit of an account."""
BALANCE = {}


def peek(account):
    return BALANCE.get(account, 0)


def consume(account, amount):
    have = BALANCE.get(account, 0)
    used = min(have, amount)
    BALANCE[account] = have - used
    return BALANCE[account]
