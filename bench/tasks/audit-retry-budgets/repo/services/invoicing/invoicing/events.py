"""Events invoicing publishes after it changes a record."""
import json
import uuid

TOPIC = "invoicing.events"
KINDS = (
    "invoice.create",
    "invoice.update",
    "invoice.cancel",
    "invoice.sync",
    "invoice.approve",
    "reminder.create",
    "reminder.update",
    "reminder.cancel",
    "reminder.sync",
    "reminder.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "invoicing", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
