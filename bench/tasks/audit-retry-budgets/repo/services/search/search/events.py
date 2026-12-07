"""Events search publishes after it changes a record."""
import json
import uuid

TOPIC = "search.events"
KINDS = (
    "query.create",
    "query.update",
    "query.cancel",
    "query.sync",
    "query.approve",
    "synonym.create",
    "synonym.update",
    "synonym.cancel",
    "synonym.sync",
    "synonym.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "search", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
