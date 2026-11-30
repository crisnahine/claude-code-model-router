"""Online orders: hold the seats, take the payment, issue the tickets."""
import secrets

import events
import gateway
import pages
import pricing
import seats
from retry import with_retries
from store import Refused

PAY_WINDOW_MS = 15 * 60 * 1000
SUMMARY = ("id", "event_id", "qty", "promo", "subtotal", "discount", "fee", "total", "status", "created_at")


def summary(order, extra=[]):
    return {key: order[key] for key in SUMMARY + tuple(extra)}


def place_order(store, gw, buyer, event_id, qty, card, promo, now):
    event = store.events[event_id]
    if not events.on_sale(event, now):
        raise Refused(409, "sales for this event have closed")
    percent = pricing.redeem_promo(store, promo)
    try:
        seats.hold(store, event_id, qty)
    except seats.SoldOut:
        pricing.release_promo(store, promo)
        raise Refused(409, "not enough seats left")
    order = {
        "id": secrets.token_hex(8),
        "buyer": buyer,
        "event_id": event_id,
        "qty": qty,
        "promo": promo,
        "status": "pending",
        "charge": None,
        "tickets": [],
        "created_at": now,
        "hold_until": now + PAY_WINDOW_MS,
    }
    order.update(pricing.quote(event["price"], qty, percent))
    with store.lock:
        store.orders[order["id"]] = order
    try:
        charge = _charge(gw, card, order)
    except gateway.GatewayTimeout:
        return order
    except gateway.Declined:
        seats.release(store, event_id, qty)
        with store.lock:
            order["status"] = "declined"
        raise Refused(402, "the card was declined")
    with store.lock:
        _settle(store, order, charge)
    return order


def _charge(gw, card, order):
    return with_retries(lambda: gw.charge(card, order["total"], key=order["id"]))


def _settle(store, order, charge):
    order["status"] = "paid"
    order["charge"] = charge["id"]
    order["tickets"] = [store.add_ticket(order["event_id"], order["buyer"], order["id"])["id"]
                        for _ in range(order["qty"])]


def _expire(store, order):
    order["status"] = "expired"
    store.events[order["event_id"]]["sold"] -= order["qty"]
    pricing.release_promo(store, order["promo"])


def expire_pending(store, gw, now):
    """Settle each order whose payment got no reply, once its window has passed: paid if the processor has the
    charge, otherwise expired, with its seats and promo use given back."""
    for order in store.stale_orders(now):
        lock = store.event_lock(order["event_id"])
        lock.acquire()
        try:
            charge = gw.find(order["id"])
        except gateway.GatewayTimeout:
            continue
        with store.lock:
            if order["status"] == "pending" and charge is not None:
                _settle(store, order, charge)
            elif order["status"] == "pending":
                _expire(store, order)
        lock.release()


def history(store, buyer, after=None, limit=pages.DEFAULT_LIMIT):
    """The buyer's orders, oldest first, a page at a time."""
    mine = store.orders_of(buyer)
    rows, cursor = pages.page(mine, key=lambda order: order["created_at"], after=after, limit=limit)
    return [summary(order) for order in rows], cursor


def sales(store, event_id):
    """Online sales of one event: tickets out, money taken and money paid back, in cents."""
    with store.lock:
        made = [dict(order) for order in store.orders.values() if order["event_id"] == event_id]
    charged = [order for order in made if order["status"] in ("paid", "refunding", "refunded")]
    return {
        "tickets": sum(order["qty"] for order in charged if order["status"] != "refunded"),
        "taken": sum(order["total"] for order in charged),
        "refunded": sum(pricing.refund_amount(order) for order in charged if order["status"] == "refunded"),
        "pending": sum(1 for order in made if order["status"] == "pending"),
    }
