"""Whether an order can be refunded at all."""
import datetime as dt

from shop import config
from shop.errors import NotRefundable


def check(order, now):
    """Raises NotRefundable unless the order was paid, and was either cancelled or delivered at most 30 days ago."""
    if order.charge_ref is None:
        raise NotRefundable(f"order {order.id} was never paid")
    if order.status == "cancelled":
        return
    if order.delivered_at is None:
        raise NotRefundable(f"order {order.id} hasn't been delivered")
    last_day = order.delivered_at.date() + dt.timedelta(days=config.REFUND_WINDOW_DAYS)
    if now.date() > last_day:
        raise NotRefundable(f"order {order.id} could be refunded until {last_day.isoformat()}")
