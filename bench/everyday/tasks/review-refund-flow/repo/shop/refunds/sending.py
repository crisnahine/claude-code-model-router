"""Hands refunds to the payment provider (docs/refunds.md, section 4)."""
import logging

from shop import config, orders
from shop.db import transaction
from shop.gateway import GatewayDeclined, GatewayTimeout
from shop.refunds import settling, store

log = logging.getLogger(__name__)


def send(conn, gateway, refund_id):
    """Sends a refund that is processing. Its event settles it later. Opens a transaction when it is declined."""
    refund = store.load(conn, refund_id)
    order = orders.load(conn, refund.order_id)
    reference = f"refund-{refund.id}"
    for attempt in range(1, config.PAYWICK_ATTEMPTS + 1):
        try:
            gateway.create_refund(
                charge=order.charge_ref,
                amount=refund.amount,
                currency=refund.currency,
                reference=reference,
                idempotency_key=f"{reference}-{attempt}",
            )
            return
        except GatewayTimeout:
            log.warning("%s: no answer from Paywick, attempt %d", reference, attempt)
        except GatewayDeclined as error:
            with transaction(conn):
                store.set_status(conn, refund.id, store.FAILED)
                settling.fail(conn, refund, f"Paywick declined it: {error}")
            return
