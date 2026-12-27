"""Which discount a line gets, and what it costs then (docs/discounts.md)."""
from . import days, money


def standing_rate(customer, day):
    found = days.in_force(customer["standing_rates"], day)
    return found["percent"] if found else 0


def quantity_rate(product, quantity):
    found = days.in_force(product["quantity_rates"], quantity)
    return found["percent"] if found else 0


def offer_rate(offers, product, day):
    """The highest rate of the offers that run on the day for a product or its group."""
    return max((offer["percent"] for offer in offers
                if offer["for"] in (product["sku"], product["group"]) and offer["from"] <= day <= offer["to"]), default=0)


def best_rate(shop, order, line):
    product = shop.product(line.sku)
    return max(standing_rate(shop.customer(order.customer), order.placed), quantity_rate(product, line.quantity),
               offer_rate(shop.offers, product, order.placed))


def apply(shop, order):
    """Work out each line anew, from the list price of the day of the order. An agreed price stays as it is."""
    for line in order.lines:
        if not line.agreed:
            line.rate = best_rate(shop, order, line)
            line.unit = money.less(shop.list_price(line.sku, order.placed), line.rate)
