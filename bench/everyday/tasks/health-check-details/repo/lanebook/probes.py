"""One probe for each dependency in the settings.

A probe is a function without arguments. It returns None when all is well, or a short text when the dependency works but
something about it needs a look. When the dependency doesn't work, the probe raises whatever comes up on the way. It sets no
time limit of its own: how long is too long is for the caller to decide."""
import json
import urllib.request
from datetime import timedelta

from lanebook import clock, timetable
from lanebook.errors import SettingsError

SOON = timedelta(days=7)


def fetch(url):
    """The JSON at an address. The default for the `fetch` of `build`."""
    with urllib.request.urlopen(url) as response:
        return json.load(response)


def database(store, now):
    """The database answers, and it has a timetable for the next week."""
    def probe():
        last, today = timetable.last_day(store), clock.local(now()).date()
        if last is None or last < today:
            raise LookupError("no slots from today on")
        return f"timetable ends on {last}" if last - today < SOON else None
    return probe


def turnstiles(url, get):
    def probe():
        gates = get(url)["gates"]
        stuck = sorted(name for name, state in gates.items() if state != "ready")
        return f"gates not ready: {', '.join(stuck)}" if stuck else None
    return probe


def payments(url, get):
    def probe():
        answer = get(url)
        if answer["merchant"] != "active":
            raise PermissionError(f"merchant is {answer['merchant']}")
        return None if answer.get("refunds", True) else "no refunds at the moment"
    return probe


def mail(url, get):
    def probe():
        queue = get(url)["queue"]
        return f"{queue} mails wait at the relay" if queue > 500 else None
    return probe


def lockers(url, get):
    def probe():
        get(url)
    return probe


OUTSIDE = {"turnstiles": turnstiles, "payments": payments, "mail": mail, "lockers": lockers}


def build(settings, store, now, get=fetch):
    """The probes by name, one for each dependency in the settings."""
    made = {}
    for dependency in settings.dependencies:
        if dependency.name == "database":
            made["database"] = database(store, now)
        elif dependency.name in OUTSIDE:
            made[dependency.name] = OUTSIDE[dependency.name](dependency.url, get)
        else:
            raise SettingsError(f"there is no probe for the dependency {dependency.name}")
    return made
