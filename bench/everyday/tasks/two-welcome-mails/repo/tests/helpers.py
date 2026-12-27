"""A clock and a relay for tests (docs/architecture.md, docs/relay.md)."""
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from postroom.app import Postroom

START = 1793520000.0  # 2026-11-01 08:00 UTC
MINUTE, HOUR, DAY = 60, 3600, 86400


class Clock:
    def __init__(self, now=START):
        self.time = now

    def now(self):
        return self.time

    def sleep(self, seconds):
        assert seconds > 0
        self.time += seconds


class Relay:
    """Pennant as their manual describes it. `answers` holds the statuses of the next requests that hand over a message,
    each a number or (number, Retry-After); `down` makes each request fail with 503."""

    def __init__(self, clock):
        self.clock = clock
        self.accepted = []
        self.answers = []
        self.down = False
        self.never = set()

    def __call__(self, method, path, headers, body):
        self.clock.time += 0.2
        if self.down:
            return 503, {}, b""
        where = urlsplit(path)
        if (method, where.path) == ("GET", "/v3/messages"):
            wanted = parse_qs(where.query)["key"][0]
            some = [m for m in self.accepted if m["key"] == wanted and m["accepted_at"] > self.clock.time - 90 * DAY]
            return self.json(200, {"messages": [{k: m[k] for k in ("id", "to", "accepted_at")} for m in some]})
        assert (method, where.path) == ("POST", "/v3/messages"), (method, path)
        return self.message(headers["idempotency-key"], json.loads(body))

    def message(self, key, message):
        if self.answers:
            status = self.answers.pop(0)
            status, wait = status if isinstance(status, tuple) else (status, None)
            return status, {"retry-after": str(wait)} if wait else {}, b""
        if message["to"] in self.never:
            return self.json(422, {"error": "no such address"})
        for old in self.accepted:
            if old["key"] == key and old["accepted_at"] > self.clock.time - DAY:
                if old["message"] != message:
                    return self.json(409, {"error": "key_reused"})
                return self.json(200, {"id": old["id"], "duplicate": True})
        new = {"id": f"msg_{len(self.accepted) + 1:04d}", "key": key, "to": message["to"], "message": message,
               "accepted_at": self.clock.time}
        self.accepted.append(new)
        return self.json(202, {"id": new["id"]})

    @staticmethod
    def json(status, value):
        return status, {"content-type": "application/json"}, json.dumps(value).encode()


class PostroomCase(unittest.TestCase):
    """self.post is a Postroom on a new file, with self.clock and self.relay outside it."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "post.sqlite3"
        self.clock = Clock()
        self.relay = Relay(self.clock)
        self.post = self.open()

    def open(self, worker="mail-1"):
        made = Postroom(self.path, self.clock, self.relay, worker=worker)
        self.addCleanup(made.db.connection.close)
        return made

    def subjects(self):
        return [m["message"]["subject"] for m in self.relay.accepted]
