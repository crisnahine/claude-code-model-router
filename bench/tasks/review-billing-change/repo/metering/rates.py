"""Tax and discount tables."""
TAX_BP = {"DE": 1900, "FR": 2000, "US": 0}
DISCOUNT_PERCENT = {"free": 0, "pro": 10, "team": 15}


def tax_bp(region):
    """Tax rate in basis points: 1900 is 19%."""
    return TAX_BP[region]


def discount_percent(plan):
    return DISCOUNT_PERCENT[plan]
