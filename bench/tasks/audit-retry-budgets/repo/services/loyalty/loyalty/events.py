"""Events loyalty publishes after it changes a record."""
import json
import uuid

TOPIC = "loyalty.events"
KINDS = (
    "member.create",
    "member.update",
    "member.cancel",
    "member.sync",
    "member.approve",
    "reward.create",
    "reward.update",
    "reward.cancel",
    "reward.sync",
    "reward.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "loyalty", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
