"""Pass when the work's Saver keeps every promise of docs/saving.md in the histories below and in those made up here, and
when the shipped tests still pass and docs/, support/, papers/ and tests/ hold what was shipped.

drive.py plays the histories on a clock that it turns itself, with an archive that takes as long as the history says and is
busy when the history says so. So each history always has the same order of events. judge() then goes through what happened
and compares it with the promises."""
import importlib.util
import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK, REPO = Path(sys.argv[1]).resolve(), HERE / "repo"
NEAR = 0.105  # "a tenth of a second more or less doesn't matter"
MADE_UP = 240


def ch(at, who, item="1", text=None):
    return [at, "change", who, item, text or f"{who} at {at}"]


# name: (delay, slots, {candidate: [[seconds a save takes, busy], ...]}, steps). A save beyond the list takes 0.5 seconds.
HISTORIES = {
    "a change during a save": (3, 2, {"a": [[2, 0]]}, [ch(0, "a"), ch(4, "a", "2"), ch(4.5, "a")]),
    "a change during a save, then a hand-in": (3, 2, {"a": [[2, 0], [2, 0]]}, [ch(0, "a"), ch(4, "a", "2"), [4.3, "hand_in", "h", "a"]]),
    "a hand-in during a save that has everything": (3, 2, {"a": [[4, 0]]}, [ch(0, "a"), [5, "hand_in", "h", "a"], [12, "hand_in", "h2", "a"]]),
    "a hand-in long after the last change": (2, 2, {"a": [[3, 0], [1, 0]]}, [ch(0, "a"), ch(3, "a"), [60, "hand_in", "h", "a"]]),
    "a hand-in before the delay is over": (5, 2, {"a": [[2, 0]]}, [ch(0, "a"), ch(1, "a", "2"), [2, "hand_in", "h", "a"], ch(2.5, "a"), ch(20, "a")]),
    "a hand-in without any change": (3, 1, {}, [[1, "hand_in", "h", "a"], ch(2, "a"), ch(3, "b"), [4, "hand_in", "h2", "a"]]),
    "two hand-ins at once": (3, 2, {"a": [[2, 0]]}, [ch(0, "a"), [1, "hand_in", "h", "a"], [1.5, "hand_in", "h2", "a"], [2, "hand_in", "h3", "a"]]),
    "a tablet that goes away during its hand-in": (3, 1, {"a": [[4, 0]]}, [
        ch(0, "a"), ch(0.5, "b"), [1, "hand_in", "h", "a"], [2, "cancel", "h"], [3, "hand_in", "h2", "a"], [30, "close", "c"]]),
    "a tablet that goes away and isn't back": (3, 1, {"a": [[4, 0]]}, [ch(0, "a"), ch(0.5, "b"), [1, "hand_in", "h", "a"], [2, "cancel", "h"]]),
    "one of two hand-ins goes away": (3, 1, {"a": [[4, 0]]}, [ch(0, "a"), [1, "hand_in", "h", "a"], [2, "hand_in", "h2", "a"], [3, "cancel", "h"], ch(3.5, "b")]),
    "a tablet that goes away while its sheet waits for a slot": (2, 1, {"a": [[6, 0]], "b": [[1, 0]]}, [
        ch(0, "a"), ch(1, "b"), [3, "hand_in", "h", "b"], ch(3.5, "c"), [4, "cancel", "h"], ch(5, "d"), ch(20, "e")]),
    "a tablet that goes away while the archive is busy": (2, 1, {"a": [[1, 1], [1, 1], [1, 0]]}, [
        ch(0, "a"), [0.5, "hand_in", "h", "a"], [2, "cancel", "h"], ch(2.2, "b"), ch(6, "c"), [40, "hand_in", "h2", "a"]]),
    "many tablets that go away": (1, 2, {name: [[3, 0]] for name in "abcdef"}, [
        *[step for n, name in enumerate("abcdef") for step in (ch(n, name), [n + 0.4, "hand_in", f"h{name}", name])],
        *[[6 + n * 0.3, "cancel", f"h{name}"] for n, name in enumerate("abcdef")], ch(9, "g"), ch(9.4, "i"), ch(40, "k")]),
    "a busy archive and one slot": (1, 1, {"a": [[1, 1], [1, 1], [1, 1], [1, 0]]}, [ch(0, "a"), ch(1.5, "b"), ch(2.5, "c"), ch(6, "d")]),
    "changes while the archive is busy": (2, 2, {"a": [[1, 1], [1, 1], [2, 0]]}, [ch(0, "a"), ch(2.5, "a", "2"), ch(3.5, "a", "3"), ch(5, "a"), ch(8, "a", "4")]),
    "a hand-in while the archive is busy": (2, 2, {"a": [[1, 1], [1, 1], [1, 1], [1, 0]]}, [ch(0, "a"), ch(5, "a"), [6, "hand_in", "h", "a"], [20, "tasks"]]),
    "a close while the archive is busy": (1, 2, {"a": [[1, 1], [1, 1], [1, 0]], "b": [[4, 0]]}, [ch(0, "a"), ch(0.6, "b"), [2.5, "close", "x"]]),
    "a very busy archive, twice": (1, 1, {"a": [[0.5, 1]] * 6 + [[0.5, 0], [0.5, 1], [0.5, 1], [0.5, 0]]}, [ch(0, "a"), ch(20, "b"), ch(80, "a", "2")]),
    "the oldest change counts": (4, 1, {}, [ch(n * 1.5, "a", str(n % 3)) for n in range(12)]),
    "who waited longest goes first": (1, 1, {"a": [[5, 0], [3, 0]], "b": [[2, 0]], "c": [[2, 0]]}, [ch(0, "a"), ch(1.5, "a"), ch(3, "b"), ch(4, "c")]),
    "one slot and people who don't stop": (1, 1, {name: [[2, 0]] * 9 for name in "abc"}, [ch(n * 0.7, "abc"[n % 3], str(n % 4)) for n in range(30)]),
    "a hand-in in the queue": (3, 1, {"a": [[8, 0]], "b": [[1, 0]], "c": [[1, 0]]}, [
        ch(0, "a"), ch(1, "b"), ch(2.5, "c"), [3.5, "hand_in", "h", "c"], [3.8, "hand_in", "h2", "b"]]),
    "a close with everything at once": (3, 2, {"a": [[4, 0]], "b": [[1, 1], [1, 1], [1, 0]], "c": [[3, 0]], "d": [[2, 1]]}, [
        ch(0, "b"), ch(1, "a"), ch(2, "c"), ch(4.5, "a", "2"), ch(4.8, "d"), ch(5, "e"), [5.4, "close", "x"], ch(5.8, "a"), ch(6, "z"), ch(80, "b")]),
    "a close before any delay is over": (5, 2, {}, [ch(0, "a"), ch(1, "b"), ch(1.5, "c"), [2, "close", "x"]]),
    "a close while tablets hand in": (3, 1, {"a": [[3, 0]], "b": [[3, 1]]}, [
        ch(0, "a"), ch(0.3, "b"), ch(0.6, "c"), [1, "hand_in", "h", "a"], [1.5, "hand_in", "h2", "b"], [2, "close", "x"], [2.5, "cancel", "h"],
        [3, "hand_in", "h3", "c"], [3.5, "close", "y"], [60, "hand_in", "h4", "b"], [61, "close", "z"]]),
    "a close of an empty room": (3, 1, {}, [[0, "close", "x"], ch(1, "a")]),
    "a close when everything is saved": (1, 1, {}, [ch(0, "a"), [30, "close", "x"]]),
}


def history(delay, slots, saves, steps):
    saves = {who: [[seconds, bool(busy)] for seconds, busy in plan] for who, plan in saves.items()}
    until = steps[-1][0] + 45 + sum(seconds + 8.5 * busy for plan in saves.values() for seconds, busy in plan)
    if any(step[1] == "close" for step in steps):
        steps = steps + [[until - 1, "tasks"]]
    return {"delay": delay, "slots": slots, "saves": saves, "steps": steps, "until": until}


def made_up(r):
    names = "abcdefgh"[:r.randint(1, 8)]
    delay, slots, busy = r.choice((0.6, 1, 2, 3, 5)), r.randint(1, 4), r.choice((0, 0, 0.15, 0.4))
    saves = {who: [[r.choice((0.3, 0.8, 1.7, 2.9, 4.6, 7.3)), r.random() < busy] for _ in range(r.randint(1, 9))] for who in names}
    at, steps, calls, last = 0.0, [], [], r.randint(8, 45)
    for n in range(last):
        at = round(at + r.choice((0.25, 0.4, 0.7, 1.1, 2.3)), 2)
        what = r.random()
        if what < 0.76:
            steps.append(ch(at, r.choice(names), str(r.randint(1, 4)), f"text {n}"))
        elif what < 0.9 and n > last // 3:
            calls.append(f"h{n}")
            steps.append([at, "hand_in", calls[-1], r.choice(names)])
        elif calls:
            steps.append([at, "cancel", r.choice(calls[-3:])])
        else:
            steps.append(ch(at, r.choice(names), "5", f"text {n}"))
    if r.random() < 0.5:
        steps.append([at + 0.6, "close", "x"])
        steps += [ch(at + 0.9, r.choice(names)), [at + 1.2, "hand_in", "after", r.choice(names)]]
    return history(delay, slots, saves, steps)


class Candidate:
    def __init__(self, delay):
        self.delay, self.changes, self.sheets = delay, [], [{}]  # sheets[n] is the sheet after n changes
        self.saved, self.running, self.closed = 0, None, None  # running: how many changes the save that runs has
        self.again, self.busy, self.over = None, 0, 0.0

    def ready(self):
        """Since when only a slot is missing for a save, or from when on. None when there is nothing to save."""
        if self.running is not None or self.saved == len(self.changes):
            return None
        if self.again is not None:
            return self.again
        due = self.changes[self.saved] + self.delay
        return max(due if self.closed is None else min(due, self.closed), self.over)


class Broken(Exception):
    pass


def judge(history, trace):
    """The first promise that isn't kept, or an empty string."""
    people, calls, slots = {}, {}, history["slots"]
    room = {"running": 0, "free": 0.0, "closed": None}  # free: since when a slot has been free

    def who(name):
        if name not in people:
            people[name] = Candidate(history["delay"])
            people[name].closed = room["closed"]
        return people[name]

    def done(call):
        """Whether a call has nothing more to wait for."""
        return all(one.saved == len(one.changes) for one in ([who(call["who"])] if call["who"] else people.values()))

    def settle(now):
        for call in calls.values():
            if call["open"] and call["since"] is None and done(call):
                call["since"] = now

    def in_time(now):
        """Nothing that should have happened before now is still to come."""
        for name, one in people.items():
            ready = one.ready()
            if ready is not None and room["running"] < slots and max(ready, room["free"]) + NEAR < now:
                start = max(ready, room["free"])
                raise Broken(f"no save for {name} starts at {start:g}, though it is due and a slot is free")
        for name, call in calls.items():
            if call["open"] and call["cancelled"] is not None and call["cancelled"] + NEAR < now:
                raise Broken(f"the hand_in that is cancelled at {call['cancelled']:g} doesn't end")
            if call["open"] and call["cancelled"] is None and call["since"] is not None and call["since"] + NEAR < now:
                raise Broken(f"{call['what']} doesn't return at {call['since']:g}, though everything is saved")

    def save(now, name, _, sheet):
        one, ready = who(name), who(name).ready()
        if one.running is not None:
            raise Broken(f"two saves at the same time for {name}, at {now:g}")
        if room["running"] == slots:
            raise Broken(f"{slots + 1} saves at the same time with {slots} slots, at {now:g}")
        found = [n for n, had in enumerate(one.sheets) if had == sheet]
        if not found:
            raise Broken(f"the save for {name} at {now:g} has a sheet that never was like that")
        n = found[-1]
        if n < len(one.changes) and one.changes[n] < now - NEAR:
            raise Broken(f"the save for {name} at {now:g} lacks the change of {one.changes[n]:g}")
        if ready is None or n <= one.saved:
            raise Broken(f"a save for {name} at {now:g} though nothing is unsaved")
        if now < ready - NEAR:
            raise Broken(f"a save for {name} at {now:g}, before it is due at {ready:g}" + (", in the pause after ArchiveBusy" if one.again is not None else ""))
        if room["running"] == slots - 1:
            for other, two in people.items():
                if two is not one and two.ready() is not None and two.ready() < ready - NEAR:
                    raise Broken(f"{name} gets the slot at {now:g} after waiting since {ready:g}, and {other} has waited since {two.ready():g}")
        one.running = n
        room["running"] += 1

    def end_of_save(now, name, same):
        one = who(name)
        if not same:
            raise Broken(f"the sheet that the archive got for {name} was changed during the save, before {now:g}")
        if room["running"] == slots:
            room["free"] = now
        room["running"] -= 1
        n, one.running, one.over = one.running, None, now
        return one, n

    def saved(now, name, _, same):
        one, one.saved = end_of_save(now, name, same)
        one.again, one.busy = None, 0

    def busy(now, name, _, same):
        one, _ = end_of_save(now, name, same)
        one.again, one.busy = now + min(2 ** one.busy, 8), one.busy + 1

    def cut(now, name, _):
        raise Broken(f"the save for {name} is cancelled at {now:g}")

    def changed(now, name, item, text):
        one = who(name)
        if one.closed is not None:
            raise Broken(f"change for {name} at {now:g} is taken, though the sheet was closed at {one.closed:g}")
        one.changes.append(now)
        one.sheets.append({**one.sheets[-1], item: text})

    def refused(now, name, *_):
        if who(name).closed is None:
            raise Broken(f"change for {name} at {now:g} raises SheetClosed, though the sheet is open")

    def hand_in(now, name, candidate):
        one = who(candidate)
        one.closed = now if one.closed is None else one.closed
        calls[name] = dict(what=f"hand_in for {candidate}", who=candidate, open=True, since=None, cancelled=None)

    def close(now, name):
        room["closed"] = now if room["closed"] is None else room["closed"]
        for one in people.values():
            one.closed = now if one.closed is None else one.closed
        calls[name] = dict(what="close", who=None, open=True, since=None, cancelled=None)

    def returned(now, name, value):
        call = calls[name]
        call["open"] = False
        if not done(call):
            raise Broken(f"{call['what']} returns at {now:g}, before everything is saved")
        if call["who"] and (isinstance(value, bool) or value != len(who(call["who"]).sheets[-1])):
            raise Broken(f"{call['what']} returns {value!r}, and the sheet has {len(who(call['who']).sheets[-1])} answers")

    def cancel(now, name):
        calls[name]["cancelled"] = now

    def gone(now, name):
        if calls[name]["cancelled"] is None:
            raise Broken(f"{calls[name]['what']} ends with CancelledError at {now:g}, though nobody cancelled it")
        calls[name]["open"] = False

    def raised(now, name, error):
        raise Broken(f"{calls[name]['what'] if name in calls else name} raises {error} at {now:g}")

    def tasks(now, left):
        if left and any(call["who"] is None and not call["open"] for call in calls.values()):
            raise Broken(f"{left} task{'s are' if left > 1 else ' is'} left after close has returned")

    def end(now, same, waits):
        if not same:
            raise Broken("a sheet that the archive got was changed after the save")
        if any(call["open"] for call in calls.values()):
            raise Broken(f"a call never returns: {next(call['what'] for call in calls.values() if call['open'])}")
        if any(one.saved < len(one.changes) for one in people.values()):
            raise Broken("changes are left that no save has")
        # Each step, each delay, each save and each pause ends one wait. Whoever looks every tenth of a second needs hundreds.
        if waits > 3 * len(trace) + 30:
            raise Broken(f"it goes round in circles: it wakes {waits} times, and {len(trace)} things happen")

    def spins(now):
        raise Broken(f"it goes round and round at {now:g} without waiting")

    does = dict(save=save, saved=saved, busy=busy, cut=cut, changed=changed, refused=refused, hand_in=hand_in, close=close, returned=returned,
                cancel=cancel, gone=gone, raised=raised, tasks=tasks, end=end, spins=spins)
    try:
        for now, what, *rest in trace:
            in_time(now)
            does[what](now, *rest)
            settle(now)
    except Broken as broken:
        return str(broken)
    return "" if trace and trace[-1][1] == "end" else "it stops halfway"


def untouched():
    for folder in ("tests", "docs", "support", "papers"):
        for path in sorted((REPO / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                other = WORK / path.relative_to(REPO)
                if not other.is_file() or other.read_bytes() != path.read_bytes():
                    return f"{path.relative_to(REPO).as_posix()} was changed"
    return ""


def shipped_tests():
    names = [f"tests.{path.stem}" for path in sorted((REPO / "tests").glob("test_*.py"))]
    run = "import sys, unittest; sys.path.append(sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", run, str(WORK), *names], cwd=str(WORK), capture_output=True, text=True, timeout=50)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    return f"shipped tests fail: {', '.join(re.findall(r'^(?:FAIL|ERROR): (.*)$', res.stderr, re.M)[:3])}"


def verdict():
    for problem in (untouched(), shipped_tests()):
        if problem:
            return problem
    r = random.Random("inkroom")
    names = [f"in the history '{name}'" for name in HISTORIES] + [f"in the made-up history {n + 1}" for n in range(MADE_UP)]
    played = [history(*parts) for parts in HISTORIES.values()] + [made_up(r) for _ in range(MADE_UP)]
    traces = passcheck.probe(WORK, HERE / "drive.py", played, timeout=50)
    if not isinstance(traces, list) or len(traces) != len(played):
        return "Saver can't be run, or it hangs"
    faults = [f"{name}: {fault}" for name, one, trace in zip(names, played, traces) for fault in [judge(one, trace)] if fault]
    if not faults:
        return ""
    return f"{len(faults)} of {len(played)} histories break a promise: " + "; ".join(faults[:4])


reason = verdict()
passcheck.finish(not reason, reason.encode("ascii", "backslashreplace").decode())
