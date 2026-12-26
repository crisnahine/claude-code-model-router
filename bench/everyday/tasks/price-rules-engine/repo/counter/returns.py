"""Credit for goods that come back (docs/handbook/returns.md)."""
from counter.money import round_half_up

FULL_DAYS, HALF_DAYS = 30, 60
FEE_PERCENT = 10


def credit(line, quantity, days, our_fault=False):
    """What the customer gets back for some units of a line of a quote, before VAT, in pence."""
    if not 1 <= quantity <= line["quantity"]:
        raise ValueError(f"the line has {line['quantity']} units, not {quantity}")
    paid = round_half_up(line["net"] * quantity, line["quantity"])
    if days > HALF_DAYS:
        return 0
    if days > FULL_DAYS:
        return round_half_up(paid, 2)
    if our_fault:
        return paid
    return paid - round_half_up(paid * FEE_PERCENT, 100)
