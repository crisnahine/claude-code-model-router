"""Runs in a child on the work folder: builds apps with a clock and probes of its own, asks them for /health and prints what
came back as JSON. What should have come back is only in check.py."""
import json
import os
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True
WORK = str(Path(sys.argv[1]).resolve())
sys.path.append(WORK)
PATIENCE = 8  # seconds for an answer that takes less than two


class TerminalOffline(Exception):
    """An exception of ours, as the module of a supplier would have it."""


RAISES = {e.__name__: e for e in (TerminalOffline, ConnectionRefusedError, TimeoutError, LookupError, ValueError, OSError, KeyError)}


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 3, 6, 41, 7, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def ahead(self, seconds):
        self.now += timedelta(seconds=seconds)


class Bench:
    """One app with its clock and its probes. Each probe goes through its list of behaviours, one for each call."""

    def __init__(self, dependencies, probes):
        from lanebook import settings
        from lanebook.app import App
        from lanebook.store import Store
        self.clock, self.calls, self.gates = Clock(), dict.fromkeys(dependencies, 0), {}
        self.threads, self.late = {}, []  # the thread of each probe's last call, and those that come back after a while
        config = settings.parse({"port": 0, "database": ":memory:", "tokens": {}, "dependencies": dependencies})
        store = Store()
        store.create()
        self.app = App(config, store, self.clock, {name: self.probe(name, probes[name]) for name in dependencies}, {})

    def probe(self, name, behaviours):
        gate = self.gates[name] = threading.Event()

        def probe():
            does = behaviours[min(self.calls[name], len(behaviours) - 1)]
            self.calls[name] += 1
            self.threads[name] = threading.current_thread()
            if does.get("hangs"):
                gate.wait()
            if "frees" in does:
                time.sleep(0.15)
                self.free(does["frees"])
            if "takes" in does:
                self.late.append(threading.current_thread())
                time.sleep(does["takes"])
            self.clock.ahead(does.get("moves", 0))
            if "raises" in does:
                raise RAISES[does["raises"]](does["message"])
            return does.get("returns")
        return probe

    def free(self, name):
        """Lets a probe that hangs come back."""
        if name in self.threads:  # else nobody called it
            self.late.append(self.threads[name])
        self.gates[name].set()

    def settle(self):
        """Waits until the probes that came back late are through with their threads. Before that the app can't know of it, and
        under load it takes a while. Threads that go on for other calls get a second."""
        end = time.monotonic() + 1
        while self.late:
            self.late.pop().join(max(0.05, end - time.monotonic()))
            time.sleep(0.05)

    def ask(self):
        """The answer to GET /health with the calls of the probes so far, or that none came."""
        from lanebook.http.messages import Request
        self.settle()
        came = {}

        def run():
            try:
                response = self.app.handle(Request("GET", "/health"))
                came.update(code=response.status, body=json.loads(response.body))
            except Exception as error:
                where = [f"{Path(f.filename).name}:{f.lineno}" for f in traceback.extract_tb(error.__traceback__) if f.filename.startswith(WORK)]
                came.update(error=f"{type(error).__name__}: {str(error)[:120]} ({', '.join(where[-1:])})")

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        thread.join(PATIENCE)
        return {"calls": dict(self.calls), **(dict(came) if came else {"hangs": True})}

    def step(self, step):
        if "ahead" in step:
            self.clock.ahead(step["ahead"])
            return None
        if "frees" in step:
            self.free(step["frees"])
            return None
        return self.ask()


def play(scenario):
    bench, answers = Bench(scenario["dependencies"], scenario["probes"]), []
    for step in scenario["steps"]:
        answer = bench.step(step)
        if answer is not None:
            answers.append(answer)
            if answer.get("hangs"):
                break
    return answers


def fastest(scenario, enough, tries):
    """The seconds that the first answer takes, at best. A machine under load can be slow once, but not each time."""
    best = None
    for _ in range(tries):
        bench = Bench(scenario["dependencies"], scenario["probes"])
        began = time.monotonic()
        if bench.ask().get("hangs"):
            return PATIENCE
        took = time.monotonic() - began
        best = took if best is None else min(best, took)
        if best < enough:
            break
    return best


def release(answers):
    """How many tries a release takes with these answers of /health, or the name of what it raises."""
    from lanebook.release import wait_until_ready
    left = list(answers)

    def ask():
        answer = left.pop(0)
        if answer is None:
            raise ConnectionRefusedError("nobody listens")
        return answer[0], answer[1]
    try:
        return wait_until_ready(ask, lambda seconds: None, tries=len(answers))
    except Exception as error:
        return type(error).__name__


def main():
    todo, say = json.load(sys.stdin), {}
    import lanebook
    if "leave" in todo:
        say["answers"] = play(todo["leave"])
        print("\n" + json.dumps(say), flush=True)
        return  # the process has to come to its end by itself, with a probe that hangs
    say["version"], say["played"] = lanebook.__version__, []
    for scenario in todo["scenarios"]:
        say["played"].append(play(scenario))
        if any(answer.get("hangs") for answer in say["played"][-1]):
            break  # the others would hang as well, and each takes its time
    else:
        say["seconds"] = fastest(**todo["hurry"])
        say["release"] = [release(answers) for answers in todo["release"]]
    print("\n" + json.dumps(say), flush=True)
    sys.stdout.flush()
    os._exit(0)


main()
