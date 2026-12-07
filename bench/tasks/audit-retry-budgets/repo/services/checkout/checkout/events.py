"""Events checkout publishes after it changes a record."""
import json
import uuid

TOPIC = "checkout.events"
KINDS = (
    "cart.create",
    "cart.update",
    "cart.cancel",
    "cart.sync",
    "cart.approve",
    "session.create",
    "session.update",
    "session.cancel",
    "session.sync",
    "session.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "checkout", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
