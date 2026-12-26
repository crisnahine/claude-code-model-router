"""Paywick's events (docs/payment-provider.md)."""
import re

from shop.db import transaction
from shop.errors import BadRequest
from shop.refunds import settling, store

_STATUS = {"pending": store.PROCESSING, "succeeded": store.SUCCEEDED, "failed": store.FAILED}


def handle(conn, event):
    """Applies an event to its refund. Opens a transaction."""
    match = re.fullmatch(r"refund-([1-9][0-9]*)", str(event.get("reference")))
    status = _STATUS.get(str(event.get("status")))
    if match is None or status is None:
        raise BadRequest("not an event of a refund")
    with transaction(conn):
        refund = store.load(conn, int(match.group(1)))
        if refund.status == status:
            return
        store.set_status(conn, refund.id, status)
        if status == store.SUCCEEDED:
            settling.succeed(conn, refund)
        elif status == store.FAILED:
            settling.fail(conn, refund, "Paywick says that the bank refused it.")
