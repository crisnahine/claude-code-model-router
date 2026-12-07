"""Events geo publishes after it changes a record."""
import json
import uuid

TOPIC = "geo.events"
KINDS = (
    "place.create",
    "place.update",
    "place.cancel",
    "place.sync",
    "place.approve",
    "zone.create",
    "zone.update",
    "zone.cancel",
    "zone.sync",
    "zone.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "geo", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
