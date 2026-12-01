"""Passing a ticket on to another account."""
import secrets

import events
from store import Refused

MAX_PASSES = 3


def transfer(store, ticket_id, to, now):
    """Give the ticket a new holder and a new code, so the old code stops working."""
    with store.lock:
        ticket = store.tickets.get(ticket_id)
        if ticket is None:
            raise Refused(404, "no such ticket")
        if ticket["holder"] == to:
            raise Refused(409, "that account already holds this ticket")
        if ticket["passes"] >= MAX_PASSES:
            raise Refused(409, "this ticket can't be passed on again")
        if not events.on_sale(store.events[ticket["event_id"]], now):
            raise Refused(409, "tickets can't be passed on once sales have closed")
        ticket["holder"] = to
        ticket["passes"] += 1
        ticket["code"] = secrets.token_hex(8)
        return ticket
