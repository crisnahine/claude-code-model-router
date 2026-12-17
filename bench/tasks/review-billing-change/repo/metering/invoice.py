"""Builds the invoice of an account for a cycle."""
from . import credits, pricing, rates


def totals(subtotal, plan, region, account):
    discount = pricing.apply_percent(subtotal, rates.discount_percent(plan))
    net = subtotal - discount
    tax = pricing.apply_percent(net, rates.tax_bp(region))
    due = net + tax
    paid = credits.consume(account, due)
    return {"net": net, "tax": tax, "credit": paid, "due": due - paid}
