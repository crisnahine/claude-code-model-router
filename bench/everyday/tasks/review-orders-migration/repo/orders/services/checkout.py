"""A customer places an order in our own shop."""
from orders import money
from orders.app import App
from orders.model import NewOrder, Order


def place_order(app: App, order: NewOrder) -> Order:
    if not order.lines:
        raise ValueError("an order needs at least one line")
    if any(line.quantity < 1 or line.unit_price_minor < 0 for line in order.lines):
        raise ValueError("a line needs a quantity of 1 or more and a price that isn't negative")
    if order.discount_minor < 0 or order.total_minor < 0:
        raise ValueError("the discount must be between nothing and the sum of the lines")
    money.exponent(order.currency)
    with app.db.transaction() as cur:
        order_id = app.writer.insert(cur, order)
        return app.reader.by_id(cur, order_id)
