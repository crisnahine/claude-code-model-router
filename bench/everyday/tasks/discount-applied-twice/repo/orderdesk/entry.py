"""New orders: placed and repeated (docs/orders.md)."""
from dataclasses import replace

from . import discounts
from .errors import DeskError
from .shop import Line, Order

MOST = 5000


def pieces(quantity):
    if not 1 <= quantity <= MOST:
        raise DeskError(f"{quantity} pieces is not a number that we can send")
    return quantity


def new_line(shop, sku, quantity, day, price=None):
    """A line at the agreed price, or else at the list price of the day."""
    sku = shop.product(sku)["sku"]
    unit = shop.list_price(sku, day) if price is None else price
    return Line(sku, pieces(quantity), unit, agreed=price is not None)


def place(shop, customer, wanted, day, prices=None, coupon=None):
    """Enter an order. `wanted` has (sku, pieces) pairs, `prices` the agreed price for some of the SKUs."""
    prices = {shop.product(sku)["sku"]: price for sku, price in (prices or {}).items()}
    order = Order(shop.next_number(), shop.customer(customer)["code"], day)
    for sku, quantity in wanted:
        sku = shop.product(sku)["sku"]
        if order.line(sku):
            raise DeskError(f"{sku} is on the order twice")
        order.lines.append(new_line(shop, sku, quantity, day, prices.pop(sku, None)))
    if prices:
        raise DeskError(f"a price for {', '.join(prices)}, which isn't on the order")
    if not order.lines:
        raise DeskError("an order needs a line")
    if coupon:
        order.coupon = shop.coupon(coupon)["code"]
    return _enter(shop, order, day, "placed")


def repeat(shop, number, day):
    """Enter an old order again, for the same customer."""
    old = shop.order(number)
    order = Order(shop.next_number(), old.customer, day, lines=[replace(line) for line in old.lines])
    return _enter(shop, order, day, f"placed, the same as {old.number}")


def _enter(shop, order, day, what):
    discounts.apply(shop, order)
    order.note(day, what)
    shop.orders.append(order)
    return order
