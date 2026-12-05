"""Events accounts publishes after it changes a record."""
import json
import uuid

TOPIC = "accounts.events"
KINDS = (
    "account.create",
    "account.update",
    "account.cancel",
    "account.sync",
    "account.approve",
    "member.create",
    "member.update",
    "member.cancel",
    "member.sync",
    "member.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "accounts", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
