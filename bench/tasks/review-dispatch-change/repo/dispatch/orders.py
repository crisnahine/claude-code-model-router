"""Orders, from placing to cancelling."""
from . import payments


def cancel(order):
    order["status"] = "cancelled"
    payments.refund(order)
    return order


def expire(order):
    payments.refund(order)
    order["status"] = "expired"
    return order
