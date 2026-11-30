"""Refunds of paid orders."""
import gateway
import pricing
import seats
from retry import with_retries
from store import Refused

REFUND_CUTOFF = 48 * 60 * 60


def refund(store, gw, order_id, now):
    """Pay the buyer back, cancel the order's tickets and put its seats back on sale."""
    order = _begin(store, order_id, now)
    _pay_back(store, gw, order, pricing.refund_amount(order))
    _cancel(store, order)
    return order


def _begin(store, order_id, now):
    """Mark a paid order as refunding, so a second request for it is turned away while this one runs."""
    with store.lock:
        order = store.orders[order_id]
        if order["status"] != "paid":
            raise Refused(409, "only a paid order can be refunded")
        if store.events[order["event_id"]]["starts_at"] - now < REFUND_CUTOFF:
            raise Refused(409, "refunds close 48 hours before the event")
        order["status"] = "refunding"
        return order


def _pay_back(store, gw, order, amount):
    try:
        with_retries(lambda: gw.refund(order["charge"], amount))
    except (gateway.Declined, gateway.GatewayTimeout) as exc:
        with store.lock:
            order["status"] = "paid"
        raise Refused(409 if isinstance(exc, gateway.Declined) else 502, "the refund did not go through") from exc


def _cancel(store, order):
    with store.lock:
        order["status"] = "refunded"
        for ticket_id in order["tickets"]:
            store.tickets.pop(ticket_id, None)
        seats.release(store, order["event_id"], order["qty"])
