"""Plans and their prices in cents."""
from . import quotes

PLANS = {"free": 0, "pro": 1900, "team": 4900}


def set_price(plan, cents):
    PLANS[plan] = cents
    quotes.drop(plan)


def raise_price(plan, cents):
    PLANS[plan] += cents
