"""Events recommendations publishes after it changes a record."""
import json
import uuid

TOPIC = "recommendations.events"
KINDS = (
    "feed.create",
    "feed.update",
    "feed.cancel",
    "feed.sync",
    "feed.approve",
    "experiment.create",
    "experiment.update",
    "experiment.cancel",
    "experiment.sync",
    "experiment.approve",
)


def envelope(kind, data):
    if kind not in KINDS:
        raise ValueError(f"unknown event kind {kind}")
    return {"id": str(uuid.uuid4()), "source": "recommendations", "kind": kind, "data": data}


def publish(ctx, kind, data):
    """Queue the event on the outbox; the relay sends it after the request's transaction commits."""
    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))
