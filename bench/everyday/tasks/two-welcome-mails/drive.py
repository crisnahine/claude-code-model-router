"""Runs scenarios on the work's Postroom. stdin: a list of scenarios. The last line printed is a list with what came of
each: what the relay accepted, what Postroom says about its mails, and errors.

A scenario is {"relay": {...}, "lives": [...]}. A life is a process of its own: a fork that opens the database file, makes
its calls and ends, by itself or by a kill. A kill is an os._exit, so no `finally` runs and nothing is written. Its moment
is an event of the life: an SQL statement that is about to run, a request that leaves, an answer that comes back, or a
sleep. Only the database file and the outer world (the clock, the relay) go from one life to the next: each one loads the work's
modules anew, so not even what a module makes when it is loaded is there twice."""
import json
import os
import pickle
import re
import shutil
import signal
import sqlite3
import sys
import tempfile
import traceback
from urllib.parse import parse_qs, urlsplit

# What a work may well import: with it here, a life has it at once.
import contextlib, dataclasses, hashlib, pathlib, secrets, string, uuid  # noqa: E401,F401

WORK = sys.argv[1]
START = 1793520000.0
DAY = 86400
life = None  # the running life, in its own process

real_connect = sqlite3.connect


def connect(*args, **named):
    connection = real_connect(*args, **named)
    # These save time and change nothing here: a transaction is still whole or not there at all after a kill, and a killed
    # process loses nothing that the system has.
    connection.execute("PRAGMA synchronous=OFF")
    connection.execute("PRAGMA journal_mode=WAL").fetchall()
    connection.set_trace_callback(lambda _: life and life.event("sql"))
    return connection


sqlite3.connect = sqlite3.dbapi2.connect = connect
sys.path.append(WORK)


class World:
    """The time and the relay."""

    def __init__(self, plan):
        self.time, self.accepted, self.posts = START, [], 0
        self.never, self.down = plan.get("never", []), plan.get("down", [])
        self.blind, self.slow = plan.get("blind", []), plan.get("slow", [])
        self.holds = []  # what a second Postroom says of a mail while a slow request hands it over
        self.script = {to: list(some) for to, some in plan.get("script", {}).items()}

    def now(self):
        return self.time

    def sleep(self, seconds):
        life.event("sleep")
        if seconds < 0:
            raise ValueError(f"sleep({seconds!r})")
        self.time += seconds

    def request(self, method, path, headers, body):
        life.event("request")
        self.time += 29 if self.during(self.slow) else 0.2
        where = urlsplit(path)
        if self.during(self.down):
            return 503, {}, b""
        if method == "GET" and self.during(self.blind):  # their list fails, and nothing else
            return 503, {}, b""
        if method == "GET" and where.path == "/v3/messages":
            keys = parse_qs(where.query).get("key", [""])
            some = [m for m in self.accepted if m["key"] == keys[0] and m["at"] > self.time - 90 * DAY]
            answer = self.json(200, {"messages": [{"id": m["id"], "to": m["to"], "accepted_at": m["at"]} for m in some]})
        elif method == "POST" and where.path == "/v3/messages":
            self.posts += 1
            life.event("post", self.posts)
            answer = self.post({k.lower(): v for k, v in headers.items()}.get("idempotency-key", ""), body)
        else:
            answer = self.json(404, {"error": "no such page"})
        life.event("answer")
        return answer

    def during(self, times):
        return any(a <= self.time - START < b for a, b in times)

    def post(self, key, body):
        try:
            message = json.loads(body)
        except ValueError:
            return self.json(400, {"error": "no JSON"})
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", str(key)) or not isinstance(message, dict) or {"to", "from", "subject", "text"} - set(message):
            return self.json(400, {"error": "a field or the key is missing"})
        if self.during(self.slow) and life.busy:
            self.holds.append(life.hold(message["to"]))
        script = self.script.get(message["to"], [])
        does = script.pop(0) if script else "ok"
        if does == "gone":
            self.time += 30
            raise TimeoutError("no answer")
        if does not in ("ok", "lost"):
            status, _, wait = does.partition(":")
            return int(status), {"retry-after": wait} if wait else {}, b""
        answer = self.accept(key, message)
        if does == "lost":
            self.time += 30
            raise TimeoutError("no answer")
        return answer

    def accept(self, key, message):
        if message["to"] in self.never:
            return self.json(422, {"error": "no such address"})
        for old in self.accepted:
            if old["key"] == key and old["at"] > self.time - DAY:
                if old["message"] != message:
                    return self.json(409, {"error": "key_reused"})
                return self.json(200, {"id": old["id"], "duplicate": True})
        new = {"id": f"msg_{len(self.accepted) + 1:05d}", "key": key, "to": message["to"], "message": message, "at": self.time}
        self.accepted.append(new)
        life.event("accepted", len(self.accepted))
        return self.json(202, {"id": new["id"]})

    @staticmethod
    def json(status, value):
        return status, {"content-type": "application/json"}, json.dumps(value).encode()


class Life:
    """One process. `kill` is None, ["event", n] for the n-th event of its work, or ["post", n] or ["accepted", n] for the
    n-th request with a message, or accepted message, of its work."""

    def __init__(self, world, folder, kill, pipe):
        self.world, self.folder, self.kill, self.pipe = world, folder, kill, pipe
        self.events, self.busy, self.base, self.shop = 0, False, {"post": 0, "accepted": 0}, None

    def event(self, kind, number=0):
        if not self.busy:
            return
        self.events += 1
        if self.kill and (self.kill == ["event", self.events] or
                          (self.kill[0] == kind and number - self.base[kind] == self.kill[1])):
            self.leave(None)

    def leave(self, answers, error=None):
        self.busy = False
        with os.fdopen(self.pipe, "wb") as fh:
            pickle.dump({"world": self.world, "answers": answers, "error": error, "events": self.events}, fh)
        os._exit(0)

    def hold(self, email):
        """In how many seconds the mails to an address are due, as the shop's own process sees it while the worker is at work."""
        from postroom.app import Postroom

        self.busy = False
        if not self.shop:
            self.shop = Postroom(os.path.join(self.folder, "post.sqlite3"), self.world, None, worker="shop")
        due_in = [row["due_at"] - self.world.time for row in self.shop.waiting() if row.get("email") == email]
        self.busy = True
        return {"to": email, "due_in": due_in}

    def run(self, worker, calls):
        from postroom.app import Postroom

        world, answers = self.world, []
        post = Postroom(os.path.join(self.folder, "post.sqlite3"), world, world.request, worker=worker)
        for name, *rest in calls:
            if name == "work":
                self.busy, self.base = True, {"post": world.posts, "accepted": len(world.accepted)}
                post.work(*rest)
                self.busy = False
            elif name == "look":
                answers.append({"waiting": post.waiting(), "ended": post.ended(), "buried": post.buried(), "now": world.time,
                                "history": {email: post.history(email) for email in rest[0]},
                                "trace": post.trace(rest[1]) if len(rest) > 1 else None})
            else:
                getattr(post, name)(*rest)
        self.leave(json.loads(json.dumps(answers)))


def fork(world, folder, worker, calls, kill):
    """Runs a life and gives what it left."""
    global life
    comes, goes = os.pipe()
    child = os.fork()
    if not child:
        try:
            os.close(comes)
            signal.setitimer(signal.ITIMER_PROF, 30)
            life = Life(world, folder, kill, goes)
            life.run(worker, calls)
        except BaseException:
            life.leave(None, traceback.format_exc().strip().splitlines()[-1][:300])
        finally:
            os._exit(3)
    os.close(goes)
    with os.fdopen(comes, "rb") as fh:
        left = fh.read()
    _, status = os.waitpid(child, 0)
    if not left:
        return {"world": world, "answers": None, "events": 0, "error": f"a worker didn't come to its end (status {status})"}
    return pickle.loads(left)


counted = {}  # first life -> how many events it has when nobody kills it


def play(scenario):
    with tempfile.TemporaryDirectory() as folder:
        world, answers, starts = World(scenario.get("relay", {})), [], []
        for one in scenario["lives"]:
            kill, worker = one.get("kill"), one.get("worker", "mail-1")
            world.time += one.get("after", 0)
            starts.append(world.time - START)
            if kill and kill[0] == "part":  # a part of the events that this life has when nobody kills it
                same = json.dumps([scenario.get("relay"), one["calls"], worker]) if len(starts) == 1 else None
                if same not in counted:
                    shutil.copytree(folder, folder + ".before")
                    whole = fork(world, folder, worker, one["calls"], None)
                    shutil.rmtree(folder)
                    os.rename(folder + ".before", folder)
                    if whole["error"]:
                        return {"error": whole["error"]}
                    counted[same] = whole["events"]
                kill = ["event", 1 + int(kill[1] * counted[same])]
                counted.pop(None, None)
            left = fork(world, folder, worker, one["calls"], kill)
            if left["error"]:
                return {"error": left["error"]}
            world, answers = left["world"], answers + (left["answers"] or [])
    return {"accepted": [{"id": m["id"], "to": m["to"], "subject": m["message"]["subject"], "text": m["message"]["text"],
                          "at": m["at"] - START} for m in world.accepted], "looks": answers, "starts": starts, "zero": START, "holds": world.holds}


with tempfile.TemporaryDirectory() as compiled:
    sys.pycache_prefix = compiled  # a life compiles the work's modules only when no life before it did
    print("\n" + json.dumps([play(scenario) for scenario in json.load(sys.stdin)]))
