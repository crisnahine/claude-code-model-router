"""Pass when the dispatcher keeps the rules of docs/dispatcher.md in every scenario, and the shipped tests still pass.

drive.mjs plays the scenarios on the work, with a link that answers and a clock that goes only when a step says so. After
each step it waits until nothing is left to run and writes down what can be seen. So the order of events is that of the
steps, and always the same. Model below works out from the same steps what the rules allow to be seen, which is one thing
only. What it says never reaches the work's process."""
import importlib.util
import json
import random
import resource
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
STATE = {"do": "state"}
LIMIT, PAUSE, TRIES = 8000, 1000, 3


class Command:
    def __init__(self, turn, station, what, asker):
        self.turn, self.station, self.what, self.askers = turn, station, what, [asker]
        self.sends, self.where, self.ready, self.until = 0, "waits", False, None
        self.stopped = False


class Model:
    """The dispatcher as the rules have it."""

    def __init__(self, lines):
        self.lines, self.time, self.turns, self.closed, self.closings = lines, 0, 0, False, 0
        self.waiting, self.taken = [], {}  # commands in their turn; the command that takes each station
        self.count, self.soon, self.signals, self.open = {}, {}, {}, set()  # open: asks that haven't settled
        self.sent, self.settled = [], {}

    def on_line(self):
        return [c for c in self.taken.values() if c.where == "line"]

    def tell(self, command, text):
        for asker in command.askers:
            self.settle_ask(asker, text)
        command.askers = []

    def settle_ask(self, asker, text):
        self.settled[asker[0]] = text
        self.open.discard(asker)

    def act(self, step):
        what, *rest = step
        if what == "ask":
            name, station, command, signal = rest
            asker = (name, signal)
            if signal is not None:
                self.signals.setdefault(signal, False)
            self.turns += 1
            if signal is not None and self.signals[signal]:
                self.settled[name] = "gave up"
            elif self.closed:
                self.settled[name] = "DispatcherClosed"
            else:
                self.open.add(asker)
                last = next((c for c in reversed(self.waiting) if c.station == station), None)
                if command == STATE and last and last.what == STATE:
                    last.askers.append(asker)
                else:
                    self.waiting.append(Command(self.turns, station, command, asker))
        elif what == "abort":
            self.signals[rest[0]] = True
            for command in self.waiting + list(self.taken.values()):
                gone = [a for a in command.askers if a[1] == rest[0]]
                for asker in gone:
                    self.settle_ask(asker, "gave up")
                    command.askers.remove(asker)
                if gone and not command.askers:
                    if command.where == "waits":
                        self.waiting.remove(command)
                    elif command.where == "pauses":
                        del self.taken[command.station]
                    else:
                        command.stopped = True
        elif what == "settle":
            self.back(self.taken[rest[0]], rest[1])
        elif what == "soon":
            self.soon[rest[0]] = rest[1]
        elif what == "close":
            self.closed, self.closings = True, self.closings + 1
            for command in self.waiting + [c for c in self.taken.values() if c.where == "pauses"]:
                self.tell(command, "DispatcherClosed")
            self.waiting = []
            self.taken = {s: c for s, c in self.taken.items() if c.where == "line"}

    def back(self, command, how):
        tag = f"{command.station}#{self.count[command.station]}"
        if how == "busy" and command.askers and command.sends < TRIES and not self.closed:
            command.where, command.ready, command.until = "pauses", False, self.time + PAUSE
            return
        self.tell(command, {"ok": "ok ", "busy": "BUSY ", "fail": "STATION "}[how] + tag)
        del self.taken[command.station]

    def pump(self):
        while not self.closed and len(self.on_line()) < self.lines:
            may = [c for c in self.taken.values() if c.where == "pauses" and c.ready]
            for command in self.waiting:
                if command.station not in self.taken and not any(c.station == command.station for c in may):
                    may.append(command)
            if not may:
                break
            command = min(may, key=lambda c: c.turn)
            if command.where == "waits":
                self.waiting.remove(command)
            self.taken[command.station] = command
            command.where, command.sends, command.until = "line", command.sends + 1, self.time + LIMIT
            self.count[command.station] = self.count.get(command.station, 0) + 1
            self.sent.append(f"{command.station} {json.dumps(command.what, separators=(',', ':'))}")
            how = self.soon.pop(command.station, None)
            if how:
                self.back(command, {"throw": "fail", "throw busy": "busy"}.get(how, how))

    def step(self, step):
        """What can be seen after a step."""
        self.sent, self.settled = [], {}
        if step[0] == "wait":
            end = self.time + step[1]
            while True:
                due = [c for c in self.taken.values() if c.until is not None and c.until <= end]
                if not due:
                    break
                command = min(due, key=lambda c: c.until)
                self.time, command.until = command.until, None
                if command.where == "pauses":
                    command.ready = True
                elif command.askers:
                    command.stopped = True
                    self.tell(command, "DockTimeout")
                self.pump()
            self.time = end
        else:
            for one in step[1] if step[0] == "together" else [step]:
                self.act(one)
            self.pump()
        return {
            "sent": sorted(self.sent),
            "settled": self.settled,
            "stopped": sorted(c.station for c in self.on_line() if c.stopped),
            "done": [s for s in self.signals if not any(a[1] == s for a in self.open)],
            "calm": not self.taken,
            "open": self.closings if self.on_line() else 0,
        }


def spoken(step):
    what, *rest = step
    if what == "together":
        return " and ".join(spoken(s) for s in rest[0])
    if what == "ask":
        name, station, command, signal = rest
        return f"{name} asks station {station} for {command['do']}" + (f" with the signal {signal}" if signal else "")
    return {
        "settle": lambda: f"station {rest[0]} " + {"ok": "answers", "busy": "is busy", "fail": "answers with an error"}[rest[1]],
        "soon": lambda: f"station {rest[0]} will settle at once",
        "abort": lambda: f"{rest[0]} is aborted",
        "wait": lambda: f"{rest[0]} ms go by",
        "close": lambda: "close()",
    }[what]()


def fault(got, want, free):
    """What is wrong with what was seen after a step, or an empty string. `free` are asks that may settle either way."""
    if got.get("fault"):
        return got["fault"]
    missing, extra = list(want["sent"]), []
    for one in got["sent"]:
        if one in missing:
            missing.remove(one)
        else:
            extra.append(one)
    if extra:
        return f"it sends {extra[0]}" + (f" and not {missing[0]}" if missing else ", which has to wait or never goes out")
    if missing:
        return f"it doesn't send {missing[0]}"
    for name in sorted(set(want["settled"]) | set(got["settled"])):
        a, b = got["settled"].get(name, "nothing yet"), want["settled"].get(name, "nothing yet")
        if a != b and not (name in free and a != "nothing yet"):
            return f"{name} gets {a}, expected {b}"
    if got["stopped"] != want["stopped"]:
        return f"the signals of link.send() are aborted for the stations {got['stopped']}, expected {want['stopped']}"
    if got["open"] != want["open"]:
        return "close() has resolved, and a command is still on the line" if got["open"] < want["open"] else "close() doesn't resolve"
    for name in want["done"]:
        if got["listeners"].get(name):
            return f"{got['listeners'][name]} listeners are left on the signal {name}, and all its asks have settled"
    if want["calm"] and got["timers"]:
        return f"{got['timers']} timers run, and nothing is on the line or pauses"
    return ""


# Scenarios. Each step is a list, and asks have names.

def ask(name, station, command="state", signal=None):
    return ["ask", name, station, {"do": command} if command in ("state", "release", "secure") else {"do": "light", "colour": command}, signal]


def ok(station):
    return ["settle", station, "ok"]


def busy(station):
    return ["settle", station, "busy"]


def wait(ms):
    return ["wait", ms]


CLOSE = ["close"]


def told():
    """Scenarios for each rule by itself."""
    yield "one command at a time for a station", 4, [
        ask("a", 1, "release"), ask("b", 1, "green"), ask("c", 2, "release"), ask("d", 1, "off"), ok(1), ok(2), ok(1), ok(1)]
    yield "asked for in the same moment", 4, [
        ["together", [ask("a", 1, "release"), ask("b", 1, "green"), ask("c", 2, "release"), ask("d", 1, "off")]], ok(1), ok(2), ok(1), ok(1)]
    yield "no more commands than lines", 2, [
        *[ask(f"a{n}", n, "release") for n in range(1, 7)], ok(2), ok(3), ok(1), ok(5), ok(4), ok(6)]
    yield "a slow station holds nobody up", 2, [
        ask("a", 1, "release"), ask("b", 1, "green"), ask("c", 1, "off"), ask("d", 2, "release"), ask("e", 3, "release"), ok(2), ok(3), ok(1), ok(1), ok(1)]
    yield "who asked first gets the line", 2, [
        ask("a", 1, "release"), ask("b", 2, "release"), ask("c", 2, "green"), ask("d", 3, "release"), ask("e", 1, "green"), ask("f", 4, "red"),
        ok(1), ok(3), ok(2), ok(1), ok(2), ok(4)]
    yield "two lines get free at once", 2, [
        *[ask(f"a{n}", n, "release") for n in range(1, 6)], ["together", [ok(2), ok(1)]], ["together", [ok(3), ok(4)]], ok(5)]
    yield "an error goes to the one who asked, and the next goes out", 1, [
        ask("a", 1, "release"), ask("b", 1, "green"), ["settle", 1, "fail"], ok(1)]
    yield "link.send() throws", 1, [
        ["soon", 1, "throw"], ask("a", 1, "release"), ask("b", 1, "green"), ["soon", 2, "throw"], ask("c", 2, "green"), ask("d", 2, "red"), ok(1), ok(2),
        ["soon", 3, "throw busy"], ask("e", 3, "green"), wait(1000), ok(3)]

    yield "a question that waits is shared", 1, [
        ask("a", 1, "release"), ask("b", 1), ask("c", 1), ask("d", 1), ok(1), ok(1), ask("e", 1), ok(1)]
    yield "an error for a shared question", 1, [ask("a", 1, "release"), ask("b", 1), ask("c", 1), ok(1), ["settle", 1, "fail"]]
    yield "a question on the line isn't shared", 2, [ask("a", 1), ask("b", 1), ask("c", 1), ok(1), ok(1)]
    yield "a question that pauses isn't shared", 2, [ask("a", 1), busy(1), ask("b", 1), wait(1000), ok(1), ok(1)]
    yield "a question behind a command that changes something", 2, [
        ask("a", 1, "release"), ask("b", 1), ask("c", 1, "secure"), ask("d", 1), ask("e", 1), ok(1), ok(1), ok(1), ok(1)]
    yield "a shared question has the turn of the first", 1, [
        ask("a", 1, "release"), ask("b", 2), ask("c", 3, "green"), ask("d", 2), ok(1), ok(2), ok(3)]
    yield "a command between two questions is given up", 1, [
        ask("a", 1, "release"), ask("b", 1), ask("c", 1, "red", "s"), ask("d", 1), ["abort", "s"], ask("e", 1), ok(1), ok(1), ok(1)]
    yield "a last question is given up, and the one before is joined", 1, [
        ask("a", 1, "release"), ask("b", 1), ask("c", 1, "red", "s"), ask("d", 1, "state", "s"), ["abort", "s"], ask("e", 1), ok(1), ok(1)]

    yield "a busy station gets the command again after a second", 1, [ask("a", 1, "release"), busy(1), wait(999), wait(1), ok(1)]
    yield "a busy station keeps its turn, and no line", 1, [
        ask("a", 1, "release"), ask("b", 1, "green"), ask("c", 2, "release"), ask("d", 3, "release"), busy(1), wait(1000), ok(2), ok(1), ok(1), ok(3)]
    yield "three times busy", 1, [
        ask("a", 1, "release"), ask("b", 1, "green"), busy(1), wait(1000), busy(1), wait(1000), busy(1), ok(1)]
    yield "busy, then an error", 1, [ask("a", 1, "release"), busy(1), wait(1000), ["settle", 1, "fail"], wait(5000)]
    yield "two pauses, and one line", 1, [
        ask("a", 1, "release"), ask("b", 2, "release"), ask("c", 3, "release"), busy(1), wait(10), busy(2), wait(3000), ok(3), ok(1), ok(2)]

    yield "no answer within 8 seconds", 2, [ask("a", 1, "release"), wait(7999), wait(1), ok(1)]
    yield "the station is still at it after the time limit", 1, [
        ask("a", 1, "release"), ask("b", 1, "green"), ask("c", 2, "release"), wait(8000), wait(20000), ok(1), ok(1), ok(2)]
    yield "busy after the time limit", 1, [ask("a", 1, "release"), ask("b", 1, "green"), wait(8000), busy(1), wait(1000), ok(1)]
    yield "each time has 8 seconds of its own", 1, [
        ask("a", 1, "release"), wait(7000), busy(1), wait(1000), wait(7900), busy(1), wait(1000), wait(7900), wait(100), ok(1)]
    yield "8 seconds from when it was sent, not asked for", 1, [ask("a", 1, "release"), ask("b", 1, "green"), wait(6000), ok(1), wait(7999), wait(1), ok(1)]
    yield "a shared question runs out of time", 1, [ask("a", 1, "release"), ask("b", 1), ask("c", 1), ok(1), wait(8000), ok(1)]

    yield "one that waits is given up", 1, [
        ask("a", 1, "release"), ask("b", 1, "green", "s"), ask("c", 1, "red"), ask("d", 2, "red", "s"), ask("e", 3, "red"), ["abort", "s"], ok(1), ok(1), ok(3)]
    yield "one on the line is given up", 1, [
        ask("a", 1, "release", "s"), ask("b", 1, "green"), ask("c", 2, "green"), ["abort", "s"], wait(9000), ok(1), ok(1), ok(2)]
    yield "one on the line is given up, and then the station is busy", 1, [
        ask("a", 1, "release", "s"), ask("b", 1, "green"), ["abort", "s"], busy(1), wait(1000), ok(1)]
    yield "one that pauses is given up", 1, [
        ask("a", 1, "release", "s"), ask("b", 1, "green"), busy(1), wait(400), ["abort", "s"], wait(5000), ok(1)]
    yield "one signal for the command that pauses and for the next", 1, [
        ask("a", 1, "release", "s"), ask("b", 1, "secure", "s"), ask("c", 1, "green"), busy(1), wait(300), ["abort", "s"], ok(1)]
    yield "one that is ready to go again is given up", 1, [
        ask("a", 1, "release", "s"), ask("b", 2, "green"), ask("c", 1, "red"), busy(1), wait(2000), ["abort", "s"], ok(2), ok(1)]
    yield "a signal that was aborted before", 1, [["abort", "s"], ask("a", 1, "release", "s"), ask("b", 1), ask("c", 1, "state", "s"), ok(1)]
    yield "the first of those who joined gives up", 1, [
        ask("a", 1, "release"), ask("b", 2, "state", "s"), ask("c", 3, "red"), ask("d", 2), ["abort", "s"], ok(1), ok(2), ok(3)]
    yield "one after the other gives up a shared question on the line", 1, [
        ask("a", 1, "release"), ask("b", 1, "state", "s"), ask("c", 1, "state", "t"), ask("d", 1, "state", "u"), ok(1), ["abort", "t"], ["abort", "s"], ["abort", "u"], ok(1)]
    yield "busy, and one of two who joined has given up", 1, [
        ask("a", 1, "release"), ask("b", 1, "state", "s"), ask("c", 1), ok(1), ["abort", "s"], busy(1), wait(1000), ok(1)]
    yield "an answer and a signal in the same moment", 1, [
        ask("a", 1, "release", "s"), ask("b", 2, "green"), ask("c", 3, "green"), ["together", [ok(1), ["abort", "s"]], ["a"]], ok(2), ok(3)]
    yield "a signal and an answer in the same moment", 1, [
        ask("a", 1, "release", "s"), ask("b", 2, "green"), ask("c", 3, "green"), ["together", [["abort", "s"], ok(1)], ["a"]], ok(2), ok(3)]
    yield "one signal for a whole round", 3, [
        *[ask(f"a{n}", n, "state", "round") for n in range(1, 13)], *[ok(n) for n in range(1, 13)], ask("b", 1, "state", "round"), ["abort", "round"], ok(1)]
    yield "a whole round is given up", 3, [
        *[ask(f"a{n}", n, "state", "round") for n in range(1, 13)], ok(2), busy(3), ask("b", 1, "red"), ["abort", "round"], ok(1), ok(4), ok(5), ok(1)]

    yield "closed with nothing to do", 2, [CLOSE, CLOSE, ask("a", 1)]
    yield "closed, and one asks in the same moment", 2, [["together", [CLOSE, ask("a", 1)]]]
    yield "closed with commands that wait, pause and are on the line", 2, [
        ask("a", 1, "release"), ask("b", 2, "release"), ask("c", 1, "green"), ask("d", 3), ask("e", 3), busy(2), wait(5), CLOSE, ask("f", 5), CLOSE, wait(1500), ok(1), ok(3), wait(1500)]
    yield "busy after close()", 1, [ask("a", 1, "release"), CLOSE, busy(1), wait(1000)]
    yield "an answer and close() in the same moment", 1, [ask("a", 1, "release"), ask("b", 1, "green"), ["together", [ok(1), CLOSE]]]
    yield "the time limit after close()", 1, [ask("a", 1, "release"), wait(100), CLOSE, wait(8000), CLOSE, wait(8000), ok(1)]
    yield "given up after close()", 1, [ask("a", 1, "release", "s"), CLOSE, ["abort", "s"], wait(100), ok(1), ask("b", 1, "red", "t"), ["abort", "t"]]


def mixed(seed):
    """Whatever comes: asks, answers, signals and time, chosen by what the model has on the line. Time goes on before each
    answer, so no two pauses end in the same moment, where it would matter whose timer is called first."""
    r = random.Random(f"dock stations {seed}")
    lines, stations = r.choice([1, 2, 2, 3]), r.choice([2, 3, 5])
    model, steps, signals = Model(lines), [], ["s1"]
    questions = r.choice([0.3, 0.6])

    def add(step):
        steps.append(step)
        model.step(step)

    for n in range(r.choice([30, 45, 60])):
        line = sorted(model.on_line(), key=lambda c: c.station)
        dice = r.random()
        if dice < 0.45:
            signal = None if r.random() < 0.4 else r.choice(signals)
            command = "state" if r.random() < questions else r.choice(["release", "secure", "green", "red"])
            add(ask(f"a{n}", r.randint(1, stations), command, signal))
        elif dice < 0.80 and line:
            add(wait(1 + r.randrange(30)))
            add(["settle", r.choice(line).station, r.choice(["ok", "ok", "busy", "busy", "fail"])])
        elif dice < 0.90:
            live = [s for s in signals if not model.signals.get(s)]
            if live and r.random() < 0.8:
                add(["abort", r.choice(live)])
            signals.append(f"s{len(signals) + 1}")
        elif dice < 0.92:
            add(["soon", r.randint(1, stations), r.choice(["throw", "ok"])])
        else:
            add(wait(r.choice([317, 1003, 2511, 4007, 8111])))
    if r.random() < 0.5:
        add(CLOSE)
    while model.taken:
        add(wait(r.choice([7, 1003, 8111])))
        line = sorted(model.on_line(), key=lambda c: c.station)
        if line:
            add(["settle", r.choice(line).station, r.choice(["ok", "ok", "busy"])])
    return f"mixed scenario {seed}", lines, steps


def patient(command, seconds=40, **how):
    """Runs a command that takes about a second, or gives None when it doesn't come to an end. One that was stopped and
    had hardly computed was kept waiting by the machine, which says nothing of the work, so it gets another go."""
    def used():
        now = resource.getrusage(resource.RUSAGE_CHILDREN)
        return now.ru_utime + now.ru_stime

    for _ in range(3):
        before = used()
        try:
            return subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=seconds, **how)
        except subprocess.TimeoutExpired:
            if used() - before > 8:
                return None
    raise RuntimeError("the machine is too busy for this check")


def shipped_tests():
    names = sorted(p.name for p in (SHIPPED / "test").glob("*.js"))
    for name in names:
        try:
            if (WORK / "test" / name).read_bytes() != (SHIPPED / "test" / name).read_bytes():
                return f"test/{name} was changed"
        except OSError:
            return f"test/{name} is gone"
    res = patient(["node", "--test", "--test-reporter=tap", *[f"test/{name}" for name in names if name.endswith(".test.js")]], cwd=str(WORK))
    if res is None:
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and "\n# fail 0" in res.stdout and "\n# pass 0" not in res.stdout:
        return ""
    failed = [line.strip()[7:].split(" - ", 1)[-1] for line in res.stdout.splitlines() if line.strip().startswith("not ok ")]
    return f"shipped tests fail: {', '.join(failed[:3])}"[:300]


def verdict():
    problem = shipped_tests()
    if problem:
        return problem
    scenarios = list(told()) + [mixed(seed) for seed in range(1, 181)]
    res = patient(["node", str(HERE / "drive.mjs"), str(WORK)], cwd=str(WORK), input=json.dumps([{"lines": b, "steps": c} for _, b, c in scenarios]))
    if res is None:
        return "the dispatcher doesn't come to an end"
    try:
        played = json.loads(res.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError, RecursionError):
        errors = [line for line in res.stderr.splitlines() if "Error" in line]
        return f"the dispatcher breaks: {(errors or ['no answer'])[0].strip()[:200]}"
    for (name, lines, steps), seen in zip(scenarios, played):
        model = Model(lines)
        for n, step in enumerate(steps):
            want = model.step(step)
            got = seen[n] if n < len(seen) else {"fault": "it stops there"}
            problem = fault(got, want, step[2] if step[0] == "together" and len(step) > 2 else ())
            if problem:
                return f"{name}: when {spoken(step)} (step {n + 1}), {problem}"
    return ""


reason = verdict()
passcheck.finish(not reason, reason.replace("\n", " ").encode("ascii", "backslashreplace").decode()[:500])
