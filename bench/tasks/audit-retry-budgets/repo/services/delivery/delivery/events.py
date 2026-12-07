"""Events delivery publishes after it changes a record."""
import json
import uuid

TOPIC = "delivery.events"
KINDS = (
    "slot.create",
    "slot.update",
    "slot.cancel",
    "slot.sync",
    "slot.approve",
    "route.create",
    "route.update",
    "route.cancel",
    "route.sync",
    "route.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "delivery", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
