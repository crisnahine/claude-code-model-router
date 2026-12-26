"""Runs scenarios on the work dir's stallbook and prints what happened. It knows nothing of what should happen: check.py
compares. The payload is {"scenarios": [{"name", "start", "settings", "database", "steps"}]}; a step is a list, its first
item the kind."""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import shutil  # noqa: E402
import sqlite3  # noqa: E402
import tempfile  # noqa: E402

sys.path.append(sys.argv[1])

connect = sqlite3.connect


def light(*args, **more):
    """The work's own connections without a journal file and without waiting for the disk: no scenario pulls the plug."""
    conn = connect(*args, **more)
    conn.execute("PRAGMA synchronous = OFF")
    conn.execute("PRAGMA journal_mode = MEMORY")
    return conn


sqlite3.connect = light

from stallbook.app import App  # noqa: E402
from stallbook.clock import FixedClock  # noqa: E402
from stallbook.config import Config  # noqa: E402
from stallbook.http.messages import Request  # noqa: E402
from stallbook.net import Response, TransportError  # noqa: E402

TOKENS = {"v": ("Vera", "viewer"), "c": ("Clem", "clerk"), "m": ("Mina", "manager")}


class Killed(BaseException):
    """Stands for the end of the process in the middle of a request."""


class Scenario:
    """Its transport answers each URL with the next entry of that URL's queue, and 200 when the queue is empty. An entry
    {"after", "call", "status"} lets so many milliseconds pass and calls our API before it answers with the status."""

    def __init__(self, plan, folder, fresh=None):
        self.path = os.path.join(folder, "work.db")
        if plan.get("database") or fresh:
            shutil.copyfile(plan.get("database") or fresh, self.path)
        self.plan = plan
        self.clock = FixedClock(plan["start"])
        self.queues = {}
        self.seen = 0
        self.sent = []
        self.open()

    def open(self):
        self.app = App(Config(database=self.path, tokens=TOKENS, **self.plan.get("settings", {})), self.clock, self)

    def last_seq(self):
        other = connect(self.path, timeout=0)
        try:
            return other.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]
        finally:
            other.close()

    def locked(self):
        """Whether somebody else can't write right now."""
        other = connect(self.path, timeout=0, isolation_level=None)
        try:
            other.execute("BEGIN IMMEDIATE")
            other.execute("ROLLBACK")
            return False
        except sqlite3.OperationalError:
            return True
        finally:
            other.close()

    def post(self, url, headers, body, timeout):
        locked = self.locked()
        self.sent.append({"url": url, "headers": {str(k).lower(): str(v) for k, v in dict(headers).items()},
                          "body": bytes(body).decode("utf-8", "backslashreplace"), "timeout": timeout, "locked": locked,
                          "log": None if locked else self.last_seq()})
        queue = self.queues.get(url)
        answer = queue.pop(0) if queue else 200
        if isinstance(answer, dict):
            request = self.sent[-1]
            self.clock.advance(milliseconds=answer.get("after", 0))
            if "call" in answer:
                request["called"] = self.call(*answer["call"])
            answer = answer["status"]
        if answer is None:
            raise TransportError("the time ran out")
        if answer == "bug":
            raise RuntimeError("a bug in the transport")
        if answer == "stop":
            raise Killed()
        status, extra = answer if isinstance(answer, list) else (answer, {})
        return Response(status, dict({"content-type": "text/plain", "server": "test"}, **extra), b"ok")

    def call(self, method, path, body=None, token="m", query=None):
        data = b"" if body is None else json.dumps(body).encode("ascii")
        answer = self.app.handle(Request(method, path, dict(query or {}), {"Authorization": "Bearer " + token}, data))
        return [answer.status, json.loads(answer.body)]

    def whole(self, path, query=None):
        """All pages of a list."""
        items, after = [], None
        while True:
            status, data = self.call("GET", path, query=dict(query or {}, limit="200", **({"after": after} if after else {})))
            if status != 200:
                return {"status": status}
            items += data["items"]
            after = data["next"]
            if after is None or len(items) > 5000:
                return items

    def events(self):
        """The events recorded since the last look."""
        rows = self.app.db.conn.execute(
            "SELECT seq, id, type, subject, occurred_at, data FROM events WHERE seq > ? ORDER BY seq", (self.seen,)).fetchall()
        self.seen = max([row[0] for row in rows] + [self.seen])
        return [[row[0], row[1], row[2], row[3], row[4], json.loads(row[5])] for row in rows]

    def find(self, event_id, endpoint_id):
        lists = [self.whole("/v1/dead-letters"), self.whole("/v1/webhook-endpoints/%s/deliveries" % endpoint_id)]
        for items in lists:
            for item in items if isinstance(items, list) else []:
                if (item["event_id"], item["endpoint_id"]) == (event_id, endpoint_id):
                    return item["id"]
        return "wd_999999"

    def run(self, kind, *rest):
        if kind == "answers":
            self.queues.setdefault(rest[0], []).extend(rest[1])
        elif kind == "advance":
            self.clock.advance(milliseconds=rest[0])
        elif kind == "tick":
            before = len(self.sent)
            raised = None
            try:
                self.app.tick()
            except Killed:
                raised = "stop"
                self.app.db.conn.close()
                self.open()
            except Exception as why:
                raised = repr(why)[:300]
            return {"sent": self.sent[before:], "raised": raised}
        elif kind == "nightly":
            self.app.nightly()
        elif kind == "reopen":
            self.app.close()
            self.open()
        elif kind == "call":
            return self.call(*rest)
        elif kind == "state":
            register = self.whole("/v1/webhook-endpoints")
            endpoints = [item["id"] for item in register]
            return {"dead": self.whole("/v1/dead-letters"),
                    "register": {item["id"]: [item.get("enabled"), item.get("disabled_reason")] for item in register},
                    "endpoints": {name: self.whole("/v1/webhook-endpoints/%s/deliveries" % name) for name in endpoints}}
        elif kind == "replay":  # event, endpoint and maybe a body
            return self.call("POST", "/v1/dead-letters/%s/replay" % self.find(*rest[:2]), *rest[2:])
        elif kind == "replay_nth":
            dead = self.whole("/v1/dead-letters")
            if not isinstance(dead, list) or not dead:
                return None
            one = dead[rest[0] % len(dead)]
            return [one["event_id"], one["endpoint_id"], self.call("POST", "/v1/dead-letters/%s/replay" % one["id"])]
        elif kind == "keep":
            shutil.copyfile(self.path, rest[0])
        else:
            raise ValueError(kind)
        return None


def main():
    results = []
    top = tempfile.mkdtemp(prefix="drive-")
    fresh = os.path.join(top, "fresh.db")
    App(Config(database=fresh, tokens=TOKENS), FixedClock()).close()  # the migrations once, not for every scenario
    for plan in json.load(sys.stdin)["scenarios"]:
        folder = tempfile.mkdtemp(prefix="drive-")
        trace = []
        try:
            scenario = Scenario(plan, folder, fresh)
            trace.append({"value": None, "events": scenario.events()})
            for step in plan["steps"]:
                value = scenario.run(*step)
                trace.append({"value": value, "events": scenario.events()})
            scenario.app.close()
        except Exception as why:
            trace.append({"error": repr(why)[:300]})
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        results.append(trace)
    shutil.rmtree(top, ignore_errors=True)
    print(json.dumps(results))


main()
