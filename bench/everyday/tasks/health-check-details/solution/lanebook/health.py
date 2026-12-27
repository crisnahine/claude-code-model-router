"""The health check: what docs/health.md says about the dependencies, made from what their probes say."""
import threading
import time
from datetime import timedelta

from lanebook import __version__, clock

KEEP = timedelta(seconds=10)
LONGEST_NOTE = 80


class Call:
    """One call of a probe, in a thread of its own. The thread is a daemon, so one that hangs doesn't outlive the process."""

    def __init__(self, probe):
        self.probe, self.began = probe, time.monotonic()
        self.back, self.seconds, self.found = threading.Event(), None, None
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            text = self.probe()
            self.found = {"status": "up"} if text is None else {"status": "limited", "note": text[:LONGEST_NOTE]}
        except BaseException as error:  # it ends the thread either way, and the check wants to know
            self.found = {"status": "down", "note": type(error).__name__}
        self.seconds = time.monotonic() - self.began
        self.back.set()

    def within(self, limit):
        """What the probe says, if it comes back within `limit` seconds of its call."""
        if self.back.wait(max(0.0, self.began + limit - time.monotonic())) and self.seconds <= limit:
            return self.found
        return {"status": "timeout"}


class Health:
    def __init__(self, dependencies, probes, clock):
        self.dependencies, self.probes, self.clock = dependencies, probes, clock
        self.last_calls = {}  # by the name of the dependency
        self.checked_at = self.answer = None

    def report(self):
        """The HTTP status and the body for GET /health: those of the last check, or of a new one when it is too old."""
        now = self.clock()
        if self.answer is None or now - self.checked_at >= KEEP:
            self.checked_at, self.answer = now, self.check(now)
        return self.answer

    def check(self, now):
        calls = {}
        for dependency in self.dependencies:
            last = self.last_calls.get(dependency.name)
            if dependency.enabled and (last is None or last.back.is_set()):
                calls[dependency.name] = self.last_calls[dependency.name] = Call(self.probes[dependency.name])
        found = {}
        for dependency in self.dependencies:
            if not dependency.enabled:
                says = {"status": "off"}
            elif dependency.name in calls:
                says = calls[dependency.name].within(dependency.timeout_ms / 1000)
            else:
                says = {"status": "timeout"}  # the last call is still running
            found[dependency.name] = {"required": dependency.required, **says}
        status = overall(found.values())
        return 503 if status == "down" else 200, {
            "status": status, "version": __version__, "checked_at": clock.stamp(now), "dependencies": found}


def overall(found):
    states = [(one["status"], one["required"]) for one in found]
    if any(required and status in ("down", "timeout") for status, required in states):
        return "down"
    return "ok" if all(status in ("up", "off") for status, _ in states) else "degraded"
