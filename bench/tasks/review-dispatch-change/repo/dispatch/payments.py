"""Charges and refunds."""
from .errors import NotRefundable


def refund(order):
    if order["status"] != "paid":
        raise NotRefundable(f"order {order['id']} is {order['status']}")
    order["refunded"] = True
    return order
