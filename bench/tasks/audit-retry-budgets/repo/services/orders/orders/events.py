"""Events orders publishes after it changes a record."""
import json
import uuid

TOPIC = "orders.events"
KINDS = (
    "order.create",
    "order.update",
    "order.cancel",
    "order.sync",
    "order.approve",
    "rma.create",
    "rma.update",
    "rma.cancel",
    "rma.sync",
    "rma.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "orders", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
