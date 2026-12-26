"""An app for the tests: a clock that stands still, a store in memory, and probes that say what the test wants."""
import json
from datetime import date, datetime, timedelta, timezone

from lanebook import settings, timetable
from lanebook.app import App
from lanebook.http.messages import Request
from lanebook.store import Store

TOKENS = {"k-token": "kiosk", "t-token": "turnstile", "o-token": "office"}
MONDAY = datetime(2026, 12, 7, 5, 0, tzinfo=timezone.utc)


class Clock:
    """Call it for the time now. It goes on only when a test says so."""

    def __init__(self, now=MONDAY):
        self.now = now

    def __call__(self):
        return self.now

    def ahead(self, **delta):
        self.now += timedelta(**delta)


def fine():
    """A probe of something that works."""


def make_app(clock=None, probes=None, dependencies=None):
    """`dependencies` as in config/lanebook.json, without them there is a database alone. A dependency that `probes` doesn't
    have works."""
    dependencies = dependencies or {"database": {"required": True, "timeout_ms": 1000}}
    config = settings.parse({"port": 0, "database": ":memory:", "tokens": {}, "dependencies": dependencies})
    store = Store()
    store.create()
    timetable.fill(store, date(2026, 12, 7), 7)
    return App(config, store, clock or Clock(), {name: (probes or {}).get(name, fine) for name in dependencies}, TOKENS)


def call(app, method, path, body=None, who=None, **query):
    """The status and the JSON of the answer. `who` is k, t or o."""
    headers = {"authorization": f"Bearer {who}-token"} if who else {}
    data = b"" if body is None else json.dumps(body).encode()
    response = app.handle(Request(method, path, query, headers, data))
    return response.status, json.loads(response.body)
