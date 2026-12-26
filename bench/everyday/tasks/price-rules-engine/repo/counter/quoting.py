"""Prices an order by the 2026 policy (docs/pricing-2026/policy.md)."""
from counter import catalog, customers, delivery, orders
from counter.money import round_half_up

# Tenths of a percent off every line
TIER_DISCOUNT = {None: 0, "Bronze": 50, "Silver": 75, "Gold": 100}
VAT_PERCENT = 20


def quote(order):
    """The quote for an order. Both are dicts, and every amount is in pence."""
    customer = customers.customer(order.get("customer"))
    lines, standard_rated = [], 0
    for sku, quantity in orders.check_lines(order):
        product = catalog.product(sku)
        gross = round_half_up(quantity * product.price, product.per)
        discount = round_half_up(gross * TIER_DISCOUNT[customer.tier], 1000)
        net = gross - discount
        lines.append({"sku": sku, "quantity": quantity, "gross": gross, "discount": discount, "net": net})
        if not product.zero_rated:
            standard_rated += net
    goods = sum(line["net"] for line in lines)
    carriage = delivery.charge(order["delivery"], goods)
    vat = round_half_up((standard_rated + carriage) * VAT_PERCENT, 100)
    return {"customer": customer.id, "date": order["date"], "lines": lines, "goods": goods, "delivery": carriage,
            "vat": vat, "total": goods + carriage + vat}
