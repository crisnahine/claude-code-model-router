"""Events ledger publishes after it changes a record."""
import json
import uuid

TOPIC = "ledger.events"
KINDS = (
    "entry.create",
    "entry.update",
    "entry.cancel",
    "entry.sync",
    "entry.approve",
    "period.create",
    "period.update",
    "period.cancel",
    "period.sync",
    "period.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "ledger", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
