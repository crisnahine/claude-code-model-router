"""Changes to an open order (docs/orders.md)."""
from . import discounts
from .entry import new_line, pieces
from .errors import DeskError


def _line(order, sku):
    line = order.line(sku.upper())
    if line is None:
        raise DeskError(f"order {order.number} has no {sku}")
    return line


def add(shop, number, sku, quantity, day, price=None):
    order = shop.open_order(number)
    line = new_line(shop, sku, quantity, order.placed, price)
    if order.line(line.sku):
        raise DeskError(f"order {number} has {line.sku} already, so change its pieces")
    order.lines.append(line)
    return _changed(shop, order, day, f"added {quantity} {line.sku}")


def set_quantity(shop, number, sku, quantity, day):
    order = shop.open_order(number)
    line = _line(order, sku)
    before, line.quantity = line.quantity, pieces(quantity)
    return _changed(shop, order, day, f"{line.sku} from {before} to {quantity}")


def remove(shop, number, sku, day):
    order = shop.open_order(number)
    line = _line(order, sku)
    if len(order.lines) == 1:
        raise DeskError(f"{line.sku} is the only line of order {number}, so cancel it")
    order.lines.remove(line)
    return _changed(shop, order, day, f"removed {line.sku}")


def move(shop, number, customer, day):
    order = shop.open_order(number)
    before, order.customer = order.customer, shop.customer(customer)["code"]
    return _changed(shop, order, day, f"moved from {before} to {order.customer}")


def set_coupon(shop, number, code, day):
    order = shop.open_order(number)
    order.coupon = shop.coupon(code)["code"]
    order.note(day, f"coupon {order.coupon}")
    return order


def close(shop, number, state, day):
    """The order has left, or the customer doesn't want it."""
    order = shop.open_order(number)
    order.state = state
    order.note(day, state)
    return order


def _changed(shop, order, day, what):
    discounts.apply(shop, order)
    order.note(day, what)
    return order
