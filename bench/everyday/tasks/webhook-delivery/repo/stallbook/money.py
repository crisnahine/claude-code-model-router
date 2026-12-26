"""Money is a whole number of pence. Nothing in this package holds an amount in a float."""
from stallbook.errors import BadRequest

CURRENCY = "GBP"


def as_json(pence):
    return {"amount": pence, "currency": CURRENCY}


def text(pence):
    """£1,204.50, and -£3.00 for a refund."""
    sign = "-" if pence < 0 else ""
    pounds, rest = divmod(abs(pence), 100)
    return f"{sign}£{pounds:,}.{rest:02d}"


def percent(pence, rate):
    """rate per cent of an amount, halves going up."""
    return (pence * rate + 50) // 100


def check_amount(value, name):
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise BadRequest(f"{name} must be a whole number of pence")
    return value
