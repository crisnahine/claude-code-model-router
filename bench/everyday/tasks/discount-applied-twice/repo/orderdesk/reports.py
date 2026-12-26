"""Figures over many orders."""
from . import totals


def roast(shop):
    """(name, grams) of each coffee that the open orders need, the heaviest first."""
    grams = {}
    for order in shop.orders:
        if order.state == "open":
            for line in order.lines:
                product = shop.product(line.sku)
                if product["grams"]:
                    coffee = product["name"].rsplit(" ", 2)[0]
                    grams[coffee] = grams.get(coffee, 0) + product["grams"] * line.quantity
    return sorted(grams.items(), key=lambda pair: (-pair[1], pair[0]))


def month(shop, wanted):
    """(customer, orders, cents without VAT) for each customer who ordered in the month, the highest sum first."""
    rows = {}
    for order in shop.orders:
        if order.placed.startswith(wanted) and order.state != "cancelled":
            sums = totals.of(shop, order)
            count, cents = rows.get(order.customer, (0, 0))
            rows[order.customer] = (count + 1, cents + sums.total - sums.vat)
    return sorted(((code, *row) for code, row in rows.items()), key=lambda row: (-row[2], row[0]))
