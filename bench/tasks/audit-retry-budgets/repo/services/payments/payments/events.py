"""Events payments publishes after it changes a record."""
import json
import uuid

TOPIC = "payments.events"
KINDS = (
    "payment.create",
    "payment.update",
    "payment.cancel",
    "payment.sync",
    "payment.approve",
    "payout.create",
    "payout.update",
    "payout.cancel",
    "payout.sync",
    "payout.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "payments", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
