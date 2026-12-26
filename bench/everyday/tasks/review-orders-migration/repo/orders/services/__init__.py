"""What can happen to an order. Each function is one transaction."""
from typing import Any

from orders.app import App, OrderNotFound
from orders.model import Order


def locked(app: App, cur: Any, number: str) -> Order:
    """The order, locked until the transaction ends."""
    order = app.reader.by_number(cur, number, lock=True)
    if order is None:
        raise OrderNotFound(number)
    return order
