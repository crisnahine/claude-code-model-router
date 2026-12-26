"""The audit trail. docs/audit-standard.md says what goes in. The collector picks the files up from the hosts."""
import json
import os

KEYS = {"at", "service", "action", "outcome", "reason", "actor", "acting_for", "target", "details", "request"}
OUTCOMES = {"done", "refused", "started", "failed"}


class TrailDown(Exception):
    """The trail didn't take an event. The gateway answers 503."""


def check_form(event):
    """Catches slips in the form of an event. It can't tell whether what is in it may be there."""
    if set(event) != KEYS:
        raise ValueError(f"an event has the keys {sorted(KEYS)}, not {sorted(event)}")
    if event["outcome"] not in OUTCOMES:
        raise ValueError(f"no outcome is called {event['outcome']!r}")
    if not isinstance(event["details"], dict):
        raise ValueError("details is a dict")


class Trail:
    """Appends events to a file, one JSON object a line, and returns when the disk has them."""

    def __init__(self, path):
        self.path = path

    def append(self, event):
        check_form(event)
        line = json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n"
        try:
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(line)
                fh.flush()
                os.fsync(fh.fileno())
        except OSError as error:
            raise TrailDown(str(error)) from error


class MemoryTrail:
    """Keeps events in a list, for tests."""

    def __init__(self):
        self.events = []

    def append(self, event):
        check_form(event)
        self.events.append(json.loads(json.dumps(event)))
