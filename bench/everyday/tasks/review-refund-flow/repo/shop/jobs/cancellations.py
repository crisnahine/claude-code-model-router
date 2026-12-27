"""Cancels the orders that customers called off before dispatch, and refunds them (docs/orders.md)."""
import logging

from shop import orders
from shop.errors import ShopError
from shop.people import SYSTEM
from shop.refunds import service

log = logging.getLogger(__name__)


def run(conn, gateway):
    """Returns how many orders it cancelled."""
    waiting = orders.in_status(conn, "cancel_requested")
    for order_id in waiting:
        orders.mark_cancelled(conn, order_id)
        try:
            service.refund_order(conn, gateway, order_id, "cancelled before dispatch", SYSTEM)
        except ShopError as error:
            log.warning("order %s is cancelled but not refunded: %s", order_id, error)
    return len(waiting)
