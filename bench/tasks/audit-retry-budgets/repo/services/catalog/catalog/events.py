"""Events catalog publishes after it changes a record."""
import json
import uuid

TOPIC = "catalog.events"
KINDS = (
    "product.create",
    "product.update",
    "product.cancel",
    "product.sync",
    "product.approve",
    "variant.create",
    "variant.update",
    "variant.cancel",
    "variant.sync",
    "variant.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "catalog", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
