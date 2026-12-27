"""Pass when the work's Hoists do in every day at the quay what docs/hoists.md says, the shipped tests pass, and every shipped
file besides quaydesk/hoists.py and the tests is as it was, with no new one beside them.

drive.py plays the days on the work, in an event loop whose clock jumps, so the order of all events is fixed and no grade hangs on
how busy the machine is. Quay below is the page as a model. There are two kinds of days:

- Days on which one thing happens at a time. Every start, end, error and call of the engineer has to come at the time and in the
  way of the model, and so has each status.
- Days with one moment in which several things happen at once: a crew goes just as it gets a hoist, two finish while a third asks,
  the quay closes in between. The acts of that moment follow each other in one turn of the loop, or with a few turns between them.
  The page leaves their order open, so what comes out must be what the model gets for one of their orders, up to the end
  of the day, when each hoist has been used again."""
import itertools
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
HOUR = 3600  # seconds that nothing here needs: the processes end themselves long before, see end_in_time() in drive.py
IN_TIME = """
import os, signal, threading, time
def count():
    for _ in range(150):
        time.sleep(1)
    os._exit(1)
signal.setitimer(signal.ITIMER_PROF, 60)
threading.Thread(target=count, daemon=True).start()
"""
NEVER = 10 ** 9
ONE, FOUR = [["north", 5]], [["north", 5], ["mole", 5], ["south", 12], ["shed", 8]]
THREE = [["south", 12], ["north", 5], ["mole", 5]]


class Quay:
    """docs/hoists.md, one event after the other. Times are in units of 0.1 ms."""

    def __init__(self, plan):
        self.plan, self.now, self.log = plan, 0, []
        self.hoists = [{"name": name, "tonnes": tonnes, "state": "free", "crew": None, "turns": 0} for name, tonnes in plan["hoists"]]
        self.answers = {name: list(answers) for name, answers in plan["inspections"].items()}
        self.crews, self.line, self.closed, self.closing, self.timers = {}, [], False, [], []

    # Time

    def later(self, seconds, act, *rest):
        self.timers.append((self.now + round(seconds * 10000), len(self.log), act, rest))

    def until(self, at, strict=True):
        while True:
            due = [timer for timer in self.timers if timer[0] <= at]
            if not due:
                break
            timer = min(due, key=lambda timer: timer[:2])
            assert not strict or [other[0] for other in due].count(timer[0]) == 1 and timer[0] < at, f"two things at {timer[0]}"
            self.timers.remove(timer)
            self.now = timer[0]
            timer[2](*timer[3])
        self.now = at

    def note(self, what, *more):
        self.log.append([self.now / 10000, what, *more])

    # What people do

    def act(self, what, *rest):
        getattr(self, what.replace(" ", "_"))(*rest)

    def ask(self, crew, vessel, load, more):
        self.crews[crew] = {"vessel": vessel, "load": load, "live": more.get("live", False), "patience": more.get("patience"),
                            "turns": more.get("turns") or 0, "at": "way", "hoist": None, "gate": None,
                            "own": more.get("own", NEVER)}  # how many steps of its own a crew that doesn't stay can take now
        self.enter(crew)

    def enter(self, crew, through=True):
        me = self.crews[crew]
        if self.closed:
            return self.gone(crew, "Closed")
        if any(other is not me and other["vessel"] == me["vessel"] and other["at"] in ("line", "hoist") for other in self.crews.values()):
            return self.gone(crew, "AlreadyThere")
        if all(me["load"] > hoist["tonnes"] for hoist in self.hoists):
            return self.gone(crew, "TooHeavy")
        me["at"] = "line"
        self.line.insert(sum(self.crews[other]["live"] for other in self.line) if me["live"] else len(self.line), crew)
        if me["patience"] is not None:
            self.later(me["patience"], self.expire, crew)
        self.go_through(None if through else crew)

    def go_through(self, itself=None):
        for crew in list(self.line):
            me = self.crews[crew]
            fit = [hoist for hoist in self.hoists if hoist["state"] == "free" and me["load"] <= hoist["tonnes"]]
            if crew in self.line and fit:
                hoist = min(fit, key=lambda hoist: hoist["tonnes"])
                hoist["state"], hoist["crew"] = "lifting", crew
                self.line.remove(crew)
                me["at"], me["hoist"] = "hoist", hoist
                self.timers = [timer for timer in self.timers if not (timer[2] == self.expire and timer[3] == (crew,))]
                self.note("start", crew, me["vessel"], hoist["name"])
                if (me["turns"] or me["gate"]) and crew != itself:
                    return self.through(crew)
        return None

    def through(self, crew):
        """What a crew does that doesn't stay: its turn is over at once, and then it may ask again."""
        me = self.crews[crew]
        while me["own"] > 0 and (me["at"] == "hoist" or me["at"] == "way" and me["turns"] > 0):
            me["own"] -= 1
            if me["at"] == "way":
                self.enter(crew, False)
            else:
                me["turns"] -= 1
                self.over(crew, None if me["turns"] > 0 else me["gate"] or "done")
        self.go_through()

    def own(self, crew):
        self.crews[crew]["own"] += 1
        if self.crews[crew]["at"] != "line":
            self.through(crew)

    def over(self, crew, how):
        me = self.crews[crew]
        hoist, me["hoist"], me["at"] = me["hoist"], None, "way"
        self.note("end", crew, me["vessel"], hoist["name"])
        if how:
            self.gone(crew, how)
        hoist["crew"] = None
        hoist["turns"] += 1
        if hoist["turns"] >= self.plan["every"] and not self.closed:
            hoist["state"] = "inspection"
            self.note("inspect", hoist["name"])
            answers = self.answers.get(hoist["name"])
            how, seconds = answers.pop(0) if answers else ("good", 50)
            if how == "never" or seconds > self.plan["limit"]:
                self.later(self.plan["limit"], self.inspected, hoist, "never")
            elif seconds:
                self.later(seconds, self.inspected, hoist, how)
            else:
                self.inspected(hoist, how)
        else:
            hoist["state"] = "free"
            self.go_through()
        self.told()

    def gone(self, crew, how):
        self.crews[crew]["at"] = "gone"
        self.note("gone", crew, self.crews[crew]["vessel"], how)

    def finish(self, crew, how="done"):
        me = self.crews[crew]
        if me["at"] == "hoist":
            self.over(crew, how)
        elif me["at"] == "line":
            me["gate"] = me["gate"] or how

    def fail(self, crew):
        self.finish(crew, "ValueError")

    def cancel(self, crew):
        if self.crews[crew]["at"] == "hoist":
            self.over(crew, "cancelled")
        elif self.crews[crew]["at"] == "line":
            self.line.remove(crew)
            self.timers = [timer for timer in self.timers if not (timer[2] == self.expire and timer[3] == (crew,))]
            self.gone(crew, "cancelled")

    def expire(self, crew):
        if self.crews[crew]["at"] == "line":
            self.line.remove(crew)
            self.gone(crew, "GaveUp")

    def inspected(self, hoist, how):
        self.note(*(("inspection cancelled", hoist["name"]) if how == "never" else ("inspected", hoist["name"], how)))
        if how == "good":
            hoist["state"], hoist["turns"] = "free", 0
            self.go_through()
        else:
            hoist["state"] = "out"
        self.told()

    def repaired(self, name):
        hoist = [hoist for hoist in self.hoists if hoist["name"] == name][0]
        if hoist["state"] == "out":
            hoist["state"], hoist["turns"] = "free", 0
            self.go_through()

    def close(self, call):
        self.closed = True
        for crew in self.line:
            self.gone(crew, "Closed")
        self.line = []
        self.timers = [timer for timer in self.timers if timer[2] != self.expire]
        self.closing.append(call)
        self.told()

    def cancel_close(self, call):
        if call in self.closing:
            self.closing.remove(call)
            self.note("close cancelled", call)

    def told(self):
        if self.closed and not any(hoist["state"] in ("lifting", "inspection") for hoist in self.hoists):
            for call in self.closing:
                self.note("closed", call)
            self.closing = []

    def status(self):
        self.note("status", {
            "hoists": [{"name": hoist["name"], "state": hoist["state"], "turns": hoist["turns"],
                        "vessel": self.crews[hoist["crew"]]["vessel"] if hoist["crew"] else None} for hoist in self.hoists],
            "line": [self.crews[crew]["vessel"] for crew in self.line]})

    # A whole day

    def step(self, at, acts, strict=True):
        self.until(round(at * 10000), strict)
        for act in acts:
            if act[0] not in ("yield", "tick"):
                self.act(*act)


def expected(plan):
    quay = Quay(plan)
    for at, *acts in plan["steps"]:
        quay.step(at, acts)
    quay.note("over", sorted(crew for crew, me in quay.crews.items() if me["at"] != "gone"))
    return quay.log


# Days on which one thing happens at a time

class Diary:
    """Writes the steps of a day, with a status after each."""

    def __init__(self, name, hoists, every=1000, limit=600, inspections=None):
        self.name, self.at, self.count = name, 0, 0
        self.plan = {"hoists": hoists, "every": every, "limit": limit, "inspections": inspections or {}, "steps": []}

    def step(self, *acts, wait=10):
        """After `wait` seconds. The thousandths differ from step to step, so that nothing falls together by chance."""
        self.at += wait
        self.count += 1
        at = self.at + self.count / 1000
        self.plan["steps"] += [[at, *acts], [round(at + 0.0004, 4), ["status"]]]

    def ask(self, crew, load=1, vessel=None, wait=10, **more):
        self.step(["ask", crew, vessel or crew.upper(), load, more], wait=wait)

    def finish(self, *crews, wait=10):
        for crew in crews:
            self.step(["finish", crew], wait=wait)

    def cancel(self, *crews, wait=10):
        for crew in crews:
            self.step(["cancel", crew], wait=wait)


def told():
    d = Diary("the smallest hoist that will do", THREE)
    for crew, load in (("a", 5), ("b", 5.0), ("c", 0.5), ("d", 6), ("e", 5.1), ("f", 12), ("g", 12.1), ("h", 2)):
        d.ask(crew, load)
    d.finish("a", "c", "h", "d", "e", "b", "f")
    yield d

    d = Diary("live catch goes first, and a small boat may pass a big one", [["north", 5], ["south", 12]])
    d.ask("a", 5), d.ask("b", 12), d.ask("c", 11), d.ask("d", 1), d.ask("e", 9, live=True), d.ask("f", 2, live=True), d.ask("g", 1)
    d.ask("h", 1, live=True)
    d.finish("a", "f", "b", "h", "e", "d", "c", "g")
    yield d

    d = Diary("a vessel asks twice", ONE)
    d.ask("a"), d.ask("b"), d.ask("c", vessel="A"), d.ask("d", vessel="B"), d.ask("e", vessel="B", live=True)
    d.finish("a"), d.ask("f", vessel="A"), d.ask("g", vessel="B"), d.finish("b"), d.ask("h", vessel="B"), d.finish("f", "h")
    yield d

    d = Diary("vessels that gave up or were refused come again", ONE)
    d.ask("a"), d.ask("b", patience=30), d.ask("c", patience=5), d.ask("d", 7), d.ask("e")
    d.cancel("e"), d.ask("f", vessel="C", wait=60), d.ask("g", vessel="E"), d.ask("h", 1, vessel="D"), d.ask("i", vessel="B", patience=100)
    d.finish("a", "f", "g", "h", "i")
    yield d

    d = Diary("the turn ends by an error, and by a cancelled task", FOUR, every=2, inspections={"north": [["good", 95]], "mole": [["broken", 30]]})
    d.ask("a"), d.ask("b"), d.ask("c", 6), d.ask("d", 12), d.ask("e"), d.ask("f"), d.ask("g", 5, live=True), d.ask("h")
    d.step(["fail", "a"]), d.cancel("b"), d.step(["fail", "g"]), d.cancel("e")
    d.finish("c", "d", "f"), d.finish("h", wait=100), d.ask("i", 5), d.ask("j", 5), d.finish("i", "j")
    yield d

    d = Diary("an inspection that goes well, one that doesn't, and one that takes too long", [["north", 5], ["mole", 5], ["south", 12]], every=1, limit=300,
              inspections={"north": [["good", 40], ["never", 0], ["good", 10]], "mole": [["broken", 25], ["good", 299]], "south": [["good", 301], ["broken", 1]]})
    for crew, load in (("a", 1), ("b", 1), ("c", 12), ("d", 1), ("e", 1), ("f", 12), ("g", 4)):
        d.ask(crew, load)
    d.step(["repaired", "north"]), d.finish("a", "b", "c", wait=2), d.step(["repaired", "south"])
    d.finish("d", wait=60), d.step(["repaired", "mole"]), d.step(["repaired", "mole"], wait=400), d.step(["repaired", "south"]), d.step(["repaired", "north"])
    d.finish("e", "f", "g"), d.ask("h", 12, wait=1000), d.step(["repaired", "south"]), d.finish("h")
    yield d

    d = Diary("an inspection that is over at once", ONE, every=1, inspections={"north": [["good", 0], ["broken", 0], ["good", 0]]})
    d.ask("a"), d.ask("b"), d.ask("c"), d.finish("a", "b"), d.step(["repaired", "north"]), d.finish("c"), d.ask("d"), d.finish("d")
    yield d

    d = Diary("the crew's task is cancelled when an inspection is due", ONE, every=1, inspections={"north": [["good", 80]]})
    d.ask("a"), d.ask("b"), d.cancel("a"), d.finish("b", wait=200), d.ask("c", wait=100), d.finish("c")
    yield d

    d = Diary("a load that only a hoist out of order can lift", [["north", 5], ["south", 12]], every=1, inspections={"south": [["broken", 5]]})
    d.ask("a", 12), d.finish("a"), d.ask("b", 12), d.ask("c", 13), d.ask("d", 3), d.finish("d"), d.step(["repaired", "north"])
    d.step(["repaired", "south"], wait=100), d.finish("b")
    yield d

    d = Diary("a repair of a hoist that works", [["north", 5], ["south", 12]], every=3)
    d.ask("a"), d.finish("a"), d.step(["repaired", "north"]), d.ask("b"), d.step(["repaired", "north"]), d.ask("c"), d.finish("b", "c"), d.ask("d"), d.finish("d")
    d.step(["repaired", "north"]), d.ask("e", wait=100), d.finish("e")
    yield d

    d = Diary("closing with vessels under the hoists and in the line", [["north", 5], ["south", 12]], every=2, inspections={"north": [["good", 200]]})
    d.ask("a"), d.finish("a"), d.ask("b"), d.finish("b"), d.ask("c"), d.ask("d"), d.ask("e", live=True, patience=500)
    d.step(["close", "x"]), d.ask("f"), d.step(["close", "y"]), d.step(["cancel close", "x"]), d.finish("c"), d.step(["close", "z"], wait=300), d.ask("g", 99)
    yield d

    d = Diary("closing while an inspection never ends, and no new one", [["north", 5], ["south", 12]], every=1, inspections={"north": [["never", 0]]})
    d.ask("a"), d.finish("a"), d.ask("b"), d.step(["close", "x"]), d.step(["cancel close", "x"]), d.step(["close", "y"]), d.finish("b"), d.step(["close", "z"], wait=900)
    yield d

    d = Diary("closing a quay on which nothing happens", FOUR)
    d.ask("a"), d.finish("a"), d.step(["close", "x"]), d.ask("b"), d.step(["close", "y"])
    yield d

    d = Diary("a crew that is through at once and asks again", ONE, every=4)
    d.ask("a"), d.ask("b", turns=3), d.ask("c"), d.finish("a"), d.finish("c"), d.ask("d", turns=9, wait=300), d.ask("e", wait=300), d.finish("e")
    yield d


def made_up(seed):
    """A day at random. The model says who is where, so that every act has something to act on."""
    rng = random.Random(f"saltgarth {seed}")
    hoists = [[name, rng.choice((3, 5, 5, 8, 12))] for name in ("north", "mole", "south", "shed")[:rng.randrange(1, 5)]]
    how = {name: [[rng.choice(("good", "good", "good", "broken", "never")), rng.choice((rng.randrange(1, 400), rng.randrange(1, 400), rng.randrange(401, 700)))] for _ in range(20)] for name, _ in hoists}
    d = Diary(f"made-up day {seed}", hoists, every=rng.choice((1, 2, 3, 5)), limit=400, inspections=how)
    quay = Quay(json.loads(json.dumps(d.plan)))
    for n in range(rng.randrange(30, 60)):
        at = {place: sorted(crew for crew, me in quay.crews.items() if me["at"] == place) for place in ("line", "hoist")}
        out = [hoist["name"] for hoist in quay.hoists if hoist["state"] == "out"]
        act = ["ask", f"c{n}", f"SG-{rng.randrange(1, 14)}", rng.choice((1, 2, 3, 4.5, 5, 7, 8, 11, 12)),
               {"live": rng.random() < 0.25, "patience": rng.choice((None, None, rng.randrange(20, 900)))}]
        if act[2] in [quay.crews[crew]["vessel"] for crew in at["line"] + at["hoist"]]:
            act[3] = 1  # the page doesn't say which error comes first when it's too heavy as well
        luck = rng.random()
        if luck < 0.4 and at["hoist"]:
            act = [rng.choice(("finish", "finish", "finish", "fail", "cancel")), rng.choice(at["hoist"])]
        elif luck < 0.5 and at["line"]:
            act = ["cancel", rng.choice(at["line"])]
        elif luck < 0.6 and out:
            act = ["repaired", rng.choice(out)]
        elif luck < 0.62:
            act = ["repaired", rng.choice(hoists)[0]]
        d.step(act, wait=rng.randrange(1, 60))
        quay.step(d.plan["steps"][-2][0], [act])
    d.step(["close", "x"])
    for crew in sorted(quay.crews):
        d.finish(crew, wait=1)
    d.step(["close", "y"], wait=2000)
    return d


# Days with one moment in which much happens at once

def moment(name, d, acts, after=()):
    """The plan of a day whose last step gets all of `acts`, with what comes after it. Then each hoist is used once more."""
    d.name = name
    d.step(*acts)
    d.storm = len(d.plan["steps"]) - 2
    for act in after:
        d.step(act)
    crews = [act[1] for _, *acts in d.plan["steps"] for act in acts if act[0] == "ask"]
    for crew in crews:
        d.finish(crew, wait=1)
    for hoist in d.plan["hoists"]:
        d.step(["repaired", hoist[0]], wait=1000)
    if not any(act[0] == "close" for _, *acts in d.plan["steps"] for act in acts):
        for n, hoist in enumerate(sorted(d.plan["hoists"], key=lambda hoist: -hoist[1])):
            d.ask(f"z{n}", hoist[1])
        for n in range(len(d.plan["hoists"])):
            d.finish(f"z{n}")
    return d


def between(acts, turns):
    out = []
    for act in acts:
        out += [act, ["yield", turns]] if turns else [act]
    return out


def races():
    two = [["north", 5], ["south", 12]]
    for turns, patience in itertools.product(range(7), (None, 9000)):
        gap = (f", with {turns} turns of the loop in between" if turns else "") + (", and all have patience for a while" if patience else "")

        def line_up(hoists, *crews, **more):
            d = Diary("", hoists, **more)
            for crew in crews:
                d.ask(crew, patience=patience)
            return d

        yield moment("a vessel goes as it is given the hoist" + gap, line_up(ONE, "a", "b", "c"), between([["finish", "a"], ["cancel", "b"]], turns))
        yield moment("a vessel goes just before it would be given the hoist" + gap, line_up(ONE, "a", "b", "c"), between([["cancel", "b"], ["finish", "a"]], turns))
        yield moment("two vessels go as they are given hoists" + gap, line_up(two, "a", "b", "c", "d", "e", "f"),
                     between([["finish", "a"], ["fail", "b"], ["cancel", "c"], ["cancel", "d"]], turns))
        yield moment("a vessel goes as it is given the hoist, and nobody else waits" + gap, line_up(ONE, "a", "b"), between([["finish", "a"], ["cancel", "b"]], turns))
        yield moment("a crew's task is cancelled as it finishes" + gap, line_up(two, "a", "b", "c", "d"), between([["finish", "a"], ["cancel", "a"], ["finish", "b"], ["cancel", "b"]], turns))
        yield moment("a crew's task is cancelled as it finishes, and an inspection is due" + gap, line_up(ONE, "a", "b", every=1, inspections={"north": [["good", 70]]}),
                     between([["finish", "a"], ["cancel", "a"]], turns))
        yield moment("a vessel goes as an inspection is due" + gap, line_up(ONE, "a", "b", "c", every=1), between([["finish", "a"], ["cancel", "b"]], turns))
        yield moment("the quay closes as a vessel is given the hoist" + gap, line_up(ONE, "a", "b", "c"), between([["finish", "a"], ["close", "x"]], turns))
        yield moment("the quay closes as a vessel goes" + gap, line_up(ONE, "a", "b", "c"), between([["cancel", "b"], ["close", "x"], ["finish", "a"]], turns))
        yield moment("the quay closes and the vessel that was given the hoist goes" + gap, line_up(ONE, "a", "b", "c"), between([["finish", "a"], ["close", "x"], ["cancel", "b"]], turns))
        yield moment("the last vessel finishes as an inspection is due and the quay closes" + gap, line_up(ONE, "a", every=1, inspections={"north": [["good", 70]]}),
                     between([["finish", "a"], ["close", "x"]], turns))
        yield moment("a vessel asks as another one finishes" + gap, line_up(ONE, "a", "b"),
                     between([["finish", "a"], ["ask", "c", "C", 1, {"live": True}], ["ask", "d", "D", 1, {}]], turns))
        yield moment("a crew that is through at once is told to go" + gap, line_up(ONE, "a", "b", "c"), between([["ask", "d", "D", 1, {"turns": 2}], ["finish", "a"], ["cancel", "c"]], turns))

        # b asks in step 2, at 20.002, and the moment is step 4, at 40.004. Its patience ends in that moment, or 0.1 ms after it began.
        d = line_up(ONE, "a")
        d.ask("b", patience=20.002), d.ask("c")
        d.expires = ["b"]
        yield moment("a vessel's patience ends as the hoist gets free" + gap, d, [["yield", turns], ["finish", "a"]])
        d = line_up(ONE, "a")
        d.ask("b", patience=20.0021), d.ask("c")
        d.expires = ["b"]
        yield moment("a vessel's patience ends as it is given the hoist" + gap, d, [["finish", "a"], ["yield", turns], ["tick", 0.0001]])
        d = Diary("", ONE, every=1, inspections={"north": [["good", 30.0031], ["good", 44]]})
        d.ask("a"), d.finish("a"), d.ask("b"), d.ask("c")
        d.ends = ["north"]
        yield moment("a vessel goes as the inspection is over" + gap, d, [["tick", 0.0001], ["yield", turns], ["cancel", "b"]])


def storm(seed):
    """A quiet day at random, and then a moment with up to four acts at once."""
    rng = random.Random(f"storm {seed}")
    hoists = [[name, rng.choice((5, 5, 8, 12))] for name in ("north", "mole", "south")[:rng.randrange(1, 4)]]
    d = Diary("", hoists, every=rng.choice((1, 2, 1000)),
              inspections={name: [[rng.choice(("good", "broken")), 40 + 7 * n + 31 * k] for k in range(9)] for n, (name, _) in enumerate(hoists)})
    crews = [f"c{n}" for n in range(len(hoists) + rng.randrange(1, 5))]
    for crew in crews:
        d.ask(crew, rng.choice((1, 1, 5, 7, 12)) if crew != "c0" else 1, live=rng.random() < 0.2, patience=rng.choice((None, 9000)))
    quay = Quay(json.loads(json.dumps(d.plan)))
    for at, *acts in d.plan["steps"]:
        quay.step(at, acts)
    under = sorted(crew for crew, me in quay.crews.items() if me["at"] == "hoist")
    line = list(quay.line)
    acts = [[rng.choice(("finish", "finish", "cancel", "fail")), crew] for crew in rng.sample(under, min(len(under), rng.randrange(1, 3)))]
    acts += [["cancel", crew] for crew in (line[:1] if rng.random() < 0.7 else rng.sample(line, min(1, len(line))))]
    acts += rng.sample([["ask", "n", "SG-99", rng.choice((1, 5)), {"live": rng.random() < 0.5}], ["close", "x"], ["cancel", rng.choice(under or crews)],
                        ["ask", "m", "SG-98", 1, {"turns": 2}]], 4 - len(acts) if len(acts) < 4 else 0)
    acts = acts if rng.random() < 0.6 else rng.sample(acts, len(acts))
    mixed = []
    for act in acts:
        mixed += [act, ["yield", rng.choice((0, 0, 1, 1, 2, 3, 4))]]
    return moment(f"made-up moment {seed}", d, [act for act in mixed if act != ["yield", 0]])


def seen(log):
    """What can be told apart after the acts of one moment: at each status, who is where, who is gone how, who had how many turns, and how often
    each hoist was inspected."""
    found, gone, starts, calls = [], {}, {}, {}
    for _, what, *more in log:
        if what == "gone":
            gone[more[0]] = more[2]
        elif what == "start":
            starts[more[0]] = starts.get(more[0], 0) + 1
        elif what in ("inspect", "closed", "error"):
            calls[what + " " + str(more[0])] = calls.get(what + " " + str(more[0]), 0) + 1
        elif what == "status":
            found.append([more[0], dict(gone), dict(starts), dict(calls)])
        elif what == "over":
            found.append(more)
    return json.loads(json.dumps(found))


def orders(d):
    """What the model sees for each order of the acts of the moment, one after the other."""
    step = d.plan["steps"][d.storm]
    acts = [act for act in step[1:] if act[0] not in ("yield", "tick")]
    acts += [["expire", crew] for crew in getattr(d, "expires", ())] + [["inspected now", name] for name in getattr(d, "ends", ())]
    # A crew that takes two turns ends the first, asks again and ends the second, and other things can come in between.
    asked = [act for act in acts if act[0] == "ask" and act[-1].get("turns")]
    acts = [[*act[:-1], {**act[-1], "own": 0}] if act in asked else act for act in acts]
    acts += [["own", act[1]] for act in asked for _ in range(2 * act[-1]["turns"] - 1)]
    tried = set()
    for order in itertools.permutations(acts):
        key = json.dumps(order)
        if key in tried or any(order.index(act) > order.index(other) for act in order for other in order
                               if act[0] == "ask" and other[0] != "ask" and act[1] == other[1]):
            continue
        tried.add(key)
        quay = Quay(json.loads(json.dumps(d.plan)))
        for n, (at, *more) in enumerate(d.plan["steps"]):
            if n != d.storm:
                quay.step(at, more, strict=False)
                continue
            quay.until(round(at * 10000) - 1, strict=False)
            quay.now += 1
            for act in order:
                if act[0] == "inspected now":
                    timer = [timer for timer in quay.timers if timer[0] - quay.now in (0, 1)][0]
                    quay.timers.remove(timer)
                    timer[2](*timer[3])
                else:
                    quay.act(*act)
            quay.timers = [timer for timer in quay.timers if timer[0] > quay.now + 1]
        quay.note("over", sorted(crew for crew, me in quay.crews.items() if me["at"] != "gone"))
        yield seen(quay.log)


# The verdict

def played(plans):
    """What drive.py says about each plan. Its child has a fixed seed for hashes, so that a set has the same order each time."""
    try:
        done = subprocess.run([sys.executable, "-s", "-E", "-B", "-c",
                               "import os, sys; os.environ['PYTHONHASHSEED'] = '0'; os.execv(sys.executable, [sys.executable, '-s', '-B', *sys.argv[1:]])",
                               str(HERE / "drive.py"), str(WORK)], cwd=WORK, input=json.dumps(plans), capture_output=True, text=True, timeout=HOUR)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the days at the quay don't come to an end"
    lines = done.stdout.strip().splitlines()
    if done.returncode or not lines:
        return f"the days at the quay can't be played: {(done.stderr.strip().splitlines() or ['no output'])[-1]}"[:300]
    try:
        return json.loads(lines[-1])
    except ValueError:
        return "the days at the quay print something else than their log"


def by_time(log):
    found = {}
    for at, *what in log:
        found.setdefault(at, []).append(json.dumps(what, sort_keys=True))
    return {at: sorted(what) for at, what in found.items()}


def readable(entries):
    return "; ".join(" ".join(str(part) for part in json.loads(entry)) for entry in entries) or "nothing"


def compare(d, got, want):
    got, want = by_time(got), by_time(want)
    for at in sorted(set(got) | set(want), key=lambda at: (at < 0, at)):
        ours, theirs = got.get(at, []), want.get(at, [])
        if ours != theirs:
            more, less = [entry for entry in ours if entry not in theirs], [entry for entry in theirs if entry not in ours]
            return f"{d.name}, second {at}: {readable(more)[:230]}. Expected: {readable(less)[:230]}"
    return ""


def compare_moment(d, log):
    got, all_orders = seen(log), []
    for want in orders(d):
        if want == got:
            return ""
        all_orders.append(want)
    errors = [more[0] for _, what, *more in log if what == "error"]
    if errors:
        return f"{d.name}: {errors[0]}"
    # The order that agrees the longest says best what went wrong.
    want = max(all_orders, key=lambda want: next((n for n, (a, b) in enumerate(zip(got, want)) if a != b), 0))
    n = next((n for n, (a, b) in enumerate(zip(got, want)) if a != b), None)
    if n is None:
        return f"{d.name}: the day has {len(got)} looks at the board, expected {len(want)}"
    at = [entry[0] for entry in log if entry[1] in ("status", "over")][n]
    return f"{d.name}, second {at}: {shown(got[n])}. Expected, for example: {shown(want[n])}"


def shown(look):
    if len(look) == 1:
        return f"still there at the end: {', '.join(look[0]) or 'nobody'}"
    status, gone, starts, calls = look
    if not isinstance(status, dict) or "hoists" not in status:
        return str(status)[:200]
    hoists = ", ".join(f"{hoist.get('name')} {hoist.get('vessel') or hoist.get('state')} after {hoist.get('turns')}" for hoist in status["hoists"])
    return f"{hoists}, line {status.get('line')}, gone {gone}, turns {starts}, {calls}"[:300]


def changed_file():
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file() and "__pycache__" not in name and name != "quaydesk/hoists.py" and not name.startswith("tests/"):
            if not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes():
                return f"{name} isn't as it was"
    # Hidden, empty and cached files, which tools leave behind, don't count.
    for path in sorted(WORK.rglob("*")):
        name = path.relative_to(WORK)
        if path.is_file() and path.stat().st_size and not any(part.startswith(".") or part == "__pycache__" for part in name.parts):
            if name.parts[0] != "tests" and not (SHIPPED / name).exists():
                return f"{name.as_posix()} is new"
    return None


def shipped_tests():
    run = IN_TIME + ("import sys, unittest; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); "
           "unittest.main(module=None, argv=['unittest', 'discover', '-s', 'tests', '-t', '.'])")
    with tempfile.TemporaryDirectory() as top:
        copy = Path(top) / "work"
        shutil.copytree(WORK, copy, ignore=shutil.ignore_patterns("__pycache__", "tests", ".git"))
        shutil.copytree(SHIPPED / "tests", copy / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        try:
            done = subprocess.run([sys.executable, "-I", "-c", run, str(copy)], cwd=copy, capture_output=True, text=True, timeout=HOUR)
        except subprocess.TimeoutExpired:
            return "the shipped tests don't come to an end"
    if done.returncode or not re.search(r"Ran [1-9]\d* tests?", done.stderr):
        failed = re.search(r"^(?:ERROR|FAIL): .*", done.stderr, re.MULTILINE)
        return f"the shipped tests fail: {failed.group(0) if failed else done.stderr.strip()[-150:]}"
    return ""


def verdict():
    quiet = [*told(), *map(made_up, range(60))]
    loud = [*races(), *map(storm, range(150))]
    logs = played([d.plan for d in quiet + loud])
    if isinstance(logs, str):
        return logs
    for d, log in zip(quiet, logs):
        fault = compare(d, log, expected(d.plan))
        if fault:
            return fault
    for d, log in zip(loud, logs[len(quiet):]):
        fault = compare_moment(d, log)
        if fault:
            return fault
    changed = changed_file()
    if changed:
        return f"the hoists do what the page says, but {changed}"
    return shipped_tests()


reason = verdict()
passcheck.finish(not reason, reason)
