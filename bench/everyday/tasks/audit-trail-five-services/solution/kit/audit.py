"""Builds the events of docs/audit-standard.md, so that each service writes them in one form."""
import datetime as dt

NOBODY = "nobody"


class Audit:
    """The trail as one service uses it."""

    def __init__(self, service, trail, clock):
        self._service = service
        self._trail = trail
        self._clock = clock

    def write(self, action, outcome, target, request, actor=NOBODY, acting_for=None, reason=None, **details):
        """One event. Raises TrailDown, and lets it through to the caller."""
        at = self._clock().astimezone(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self._trail.append({"at": at, "service": self._service, "action": action, "outcome": outcome, "reason": reason,
                            "actor": actor, "acting_for": acting_for, "target": target, "details": details,
                            "request": request})

    def by(self, caller, action, outcome, target, reason=None, **details):
        """An event of a call that has a Caller."""
        acting_for = None if caller.acting_for is None else f"tenant:{caller.acting_for}"
        self.write(action, outcome, target, caller.request_id, f"{caller.kind}:{caller.id}", acting_for, reason,
                   **details)

    def done(self, caller, action, target, **details):
        self.by(caller, action, "done", target, **details)

    def refused(self, caller, action, target, reason="no_permission"):
        self.by(caller, action, "refused", target, reason)
