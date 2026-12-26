"""Asking for a refund."""
from shop import audit, clock, orders
from shop.db import transaction
from shop.refunds import amounts, approval, policy, sending, store


def refund_order(conn, gateway, order_id, actor, items=None, reason=""):
    """Asks for a refund of `items`, {line id: units}, or of all that is left of the order, for `actor`.

    Returns the refund, which waits for approval, is on its way, or was declined at once. Opens transactions of its own.
    """
    with transaction(conn):
        order = orders.load(conn, order_id)
        policy.check(order, clock.now())
        units, shipping = store.taken(conn, order.id)
        quote = amounts.quote(order, items, units, shipping)
        waits = approval.needed(quote.total, order.currency)
        status = store.AWAITING_APPROVAL if waits else store.PROCESSING
        refund_id = store.create(conn, order, quote, status, actor.id, reason)
        audit.record(conn, actor.id, "refund.requested", f"refund-{refund_id}", reason)
    if not waits:
        sending.send(conn, gateway, refund_id)
    return store.load(conn, refund_id)
