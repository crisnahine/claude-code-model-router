"""Refunds that a supervisor has to look at first (docs/refunds.md, section 3)."""
from shop import audit, config
from shop.db import transaction
from shop.errors import Conflict, Forbidden
from shop.refunds import sending, store


def needed(amount, currency):
    """Whether a refund waits for a supervisor."""
    return amount > config.APPROVAL_LIMIT[currency]


def _decide(conn, refund_id, actor, status):
    if not actor.is_supervisor:
        raise Forbidden("only a supervisor decides on refunds")
    with transaction(conn):
        refund = store.load(conn, refund_id)
        if refund.requested_by == actor.id:
            raise Forbidden("somebody else has to decide on a refund that you asked for")
        if not store.decide(conn, refund.id, status, actor.id):
            raise Conflict(f"refund {refund.id} is {refund.status}")
        audit.record(conn, actor.id, "refund.approved" if status == store.PROCESSING else "refund.rejected",
                     f"refund-{refund.id}")


def approve(conn, gateway, refund_id, actor):
    """Approves a refund and sends it. Opens transactions of its own."""
    _decide(conn, refund_id, actor, store.PROCESSING)
    sending.send(conn, gateway, refund_id)
    return store.load(conn, refund_id)


def reject(conn, refund_id, actor):
    """Rejects a refund, which frees its units. Opens a transaction."""
    _decide(conn, refund_id, actor, store.REJECTED)
    return store.load(conn, refund_id)
