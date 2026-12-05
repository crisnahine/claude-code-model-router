"""Events identity publishes after it changes a record."""
import json
import uuid

TOPIC = "identity.events"
KINDS = (
    "login.create",
    "login.update",
    "login.cancel",
    "login.sync",
    "login.approve",
    "token.create",
    "token.update",
    "token.cancel",
    "token.sync",
    "token.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "identity", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
