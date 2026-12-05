"""Events notifications publishes after it changes a record."""
import json
import uuid

TOPIC = "notifications.events"
KINDS = (
    "message.create",
    "message.update",
    "message.cancel",
    "message.sync",
    "message.approve",
    "preference.create",
    "preference.update",
    "preference.cancel",
    "preference.sync",
    "preference.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "notifications", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
