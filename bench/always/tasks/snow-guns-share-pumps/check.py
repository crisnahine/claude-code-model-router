"""Pass when the pump house, the guns and the nights of the work do what docs/pumphouse.md, docs/guns.md and docs/plan.md say.

probe.py plays some hundred scenarios on the work, on a clock that jumps, so the order of events is always the one that the
scenario asks for: a grant is handed back and its next owner cancelled at the same moment, two guns want what is left of water
and air, a gun is stopped again while its valve shuts. House and Guns below work out from the same steps what the pages ask
for. Then the simulation has to give the nights in data/ as the pages have them, the shipped tests have to pass, and docs/,
data/ and the tests have to be as they were."""
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"


class Tie(Exception):
    """Two things that have nothing to do with each other are due at the same moment, so the pages don't say which is first."""


# What the pages ask for.

class House:
    """docs/pumphouse.md, one event after the other. `served` is called with the name of each one that gets its water and air."""

    def __init__(self, water, air, served=None):
        self.size, self.line, self.states, self.asked = [water, air], [], {}, {}
        self.closed, self.closes, self.leaves, self.served = False, {}, {}, served or (lambda name: None)

    def out(self):
        has = [self.asked[name] for name, state in self.states.items() if state == "has it"]
        return [sum(water for water, _ in has), sum(air for _, air in has)]

    def too_much(self, name):
        return any(want > size for want, size in zip(self.asked[name], self.size))

    def serve(self):
        while self.line and all(have + want <= size for have, want, size in zip(self.out(), self.asked[self.line[0]], self.size)):
            name = self.line.pop(0)
            self.states[name] = "has it"
            self.served(name)
        for name, state in self.closes.items():
            if state is None and self.out() == [0, 0]:
                self.closes[name] = "done"

    def leave(self, name, state):
        if name in self.line:
            self.line.remove(name)
        self.states[name] = state

    def ask(self, name, water, air, urgent=False, patience=None, now=0):
        self.asked[name], self.states[name] = (water, air), "waits"
        if self.closed or self.too_much(name):
            self.states[name] = "Closed" if self.closed else "TooMuch"
            return
        self.urgent = getattr(self, "urgent", set()) | ({name} if urgent else set())
        place = len([one for one in self.line if one in self.urgent]) if urgent else len(self.line)
        self.line.insert(place, name)
        self.serve()
        if self.states[name] == "waits" and patience is not None:
            self.leaves[name] = now + patience
            if patience == 0:
                self.lose_patience(now)

    def lose_patience(self, now):
        for name, moment in sorted(self.leaves.items(), key=lambda one: one[1]):
            if moment <= now and self.states[name] == "waits":
                self.leave(name, "OutOfPatience")
                self.serve()

    def give(self, name):
        if self.states[name] == "has it":
            self.states[name] = "given"
            self.serve()

    def cancel(self, *names):
        """Of tasks whose draw hasn't returned: all of them are out before anybody is served."""
        for name in names:
            self.leave(name, "cancelled")
        self.serve()

    def resize(self, water, air):
        self.size = [size if new is None else new for new, size in zip((water, air), self.size)]
        for name in [one for one in self.line if self.too_much(one)]:
            self.leave(name, "TooMuch")
        self.serve()

    def close(self, name):
        self.closed = True
        for one in list(self.line):
            self.leave(one, "Closed")
        self.closes[name] = None
        self.serve()

    def do(self, now, what, *rest):
        if what == "ask":
            self.ask(*rest, now=now)
        elif what == "give and ask":
            self.give(rest[0])
            self.ask(*rest[1:], now=now)
        elif what in ("give", "cancel", "resize", "close"):
            getattr(self, what)(*rest)
        elif what == "cancel close" and self.closes[rest[0]] is None:
            self.closes[rest[0]] = "cancelled"

    def step(self, now, does):
        self.lose_patience(now)
        for what in does:
            self.do(now, *what)
        return {"out": self.out(), "line": list(self.line), "states": dict(self.states), "closes": dict(self.closes)}


class Guns:
    """docs/guns.md and docs/plan.md, as a list of what is due."""

    def __init__(self, script):
        self.guns = {gun["name"]: gun for gun in script["guns"]}
        self.house = House(script["water"], script["air"], self.served)
        self.now, self.due, self.count, self.seen = 0, [], 0, []
        self.turns = {name: [] for name in self.guns}  # the runs of each gun, the one that goes first
        self.runs, self.diary, self.ends, self.outcomes, self.flows = {}, [], {}, {}, []
        self.times = {name: 0 for name in self.guns}  # how often each valve was opened
        self.stops, self.script = [], script

    def at(self, moment, what, *rest):
        self.count += 1
        self.due.append((moment, self.count, what, rest))

    def note(self, run, what):
        self.diary.append([run["gun"], what, round(self.now, 3)])

    def begin(self, name, gun, minutes):
        self.runs[name] = {"gun": gun, "minutes": minutes, "state": "queues", "stopped": False, "failed": False, "turn": 0}
        self.turns[gun].append(name)
        if self.turns[gun][0] == name:
            self.asks(name)

    def asks(self, name):
        run, gun = self.runs[name], self.guns[self.runs[name]["gun"]]
        run["state"] = "waits"
        self.house.ask(name, gun["water"], gun["air"], gun["urgent"])
        if self.house.states[name] in ("TooMuch", "Closed"):
            self.over(name, self.house.states[name])

    def served(self, name):
        run = self.runs[name]
        run["state"] = "opens"
        self.times[run["gun"]] += 1
        self.note(run, "opens")
        self.at(self.now + self.guns[run["gun"]]["opens"], "open", name, run["turn"])

    def fails(self, run):
        return self.guns[run["gun"]]["fails"].get(str(self.times[run["gun"]]))

    def open(self, name, turn):
        run = self.runs[name]
        if run["turn"] != turn:
            return
        if self.fails(run) == "open":
            run["failed"] = True
            self.shuts(name, turn)
        else:
            self.at(self.now + run["minutes"] * 60, "shuts", name, turn)

    def shuts(self, name, turn):
        run = self.runs[name]
        if run["turn"] == turn:
            run["turn"], run["state"] = turn + 1, "shuts"
            self.note(run, "shuts")
            self.at(self.now + self.guns[run["gun"]]["shuts"], "shut", name)

    def shut(self, name):
        run = self.runs[name]
        self.note(run, "shut")
        failed = run["failed"] or self.fails(run) == "shut"
        self.house.give(name)
        self.over(name, "either" if failed and run["stopped"] else "ValveError" if failed else "cancelled" if run["stopped"] else "done")

    def over(self, name, outcome):
        run = self.runs[name]
        run["state"], self.outcomes[name], self.ends[name] = "over", outcome, round(self.now, 3)
        turns = self.turns[run["gun"]]
        first = turns[0] == name
        turns.remove(name)
        if first and turns:
            self.asks(turns[0])

    def stop(self, *names):
        """Stops runs at one moment, so that none of them gets what another one leaves."""
        names = [name for name in names if self.runs[name]["state"] != "over"]
        waiting = [name for name in names if self.runs[name]["state"] in ("queues", "waits")]
        for name in waiting:
            self.runs[name]["state"], self.outcomes[name], self.ends[name] = "over", "cancelled", round(self.now, 3)
        firsts = [gun for gun, turns in self.turns.items() if turns and turns[0] in waiting]
        for turns in self.turns.values():
            turns[:] = [name for name in turns if name not in waiting]
        self.house.cancel(*[name for name in waiting if name in self.house.line])
        for gun in firsts:
            if self.turns[gun]:
                self.asks(self.turns[gun][0])
        for name in names:
            if name not in waiting:
                self.runs[name]["stopped"] = True
                if self.runs[name]["state"] != "shuts":
                    self.shuts(name, self.runs[name]["turn"])

    def do(self, what, *rest):
        if what == "run":
            self.begin(*rest)
        elif what == "stop":
            self.stop(rest[0])
        elif what == "resize":
            self.house.resize(*rest)
            for name in [name for name, state in self.house.states.items() if state == "TooMuch" and self.runs[name]["state"] == "waits"]:
                self.over(name, "TooMuch")
        elif what == "night":
            for number, (gun, after, minutes) in enumerate(self.script["night"]):
                self.outcomes[number] = "cancelled"
                self.at(self.now + after, "begins", number, gun, minutes)
        elif what == "stop night":
            self.due = [one for one in self.due if one[2] != "begins"]
            self.stop(*list(self.runs))
            self.stops.append(rest[0])

    def play(self):
        for moment, does in self.script["steps"]:
            self.at(moment, "step", does)
        last, gave = -1, False
        while self.due:
            self.due.sort()
            self.now, _, what, rest = self.due.pop(0)
            if what in ("shut", "begins", "step") and rest[0] not in ([["night"]], [["look"]]):  # the others don't change what is out or who waits
                # Two guns can give back at one moment: it's the same in either order, if none of the two asks again out of turn.
                gives = what == "shut" and not (self.guns[self.runs[rest[0]]["gun"]]["urgent"] and self.turns[self.runs[rest[0]]["gun"]][1:])
                if self.now - last < 0.01 and not (gives and gave):
                    raise Tie(f"{what} at {self.now}")
                last, gave = self.now, gives
            if what == "step":
                for one in rest[0]:
                    self.do(*one)
                flowing = [self.guns[run["gun"]] for run in self.runs.values() if run["state"] in ("opens", "shuts")]
                self.flows.append([self.house.out(), [sum(gun["water"] for gun in flowing), sum(gun["air"] for gun in flowing)]])
            else:
                getattr(self, {"begins": "begin"}.get(what, what))(*rest)
            if not self.due and self.house.line:
                raise Tie("somebody waits for ever")
        return self


# Scenarios for the pump house alone.

def ask(name, water, air=1, urgent=False, patience=None):
    return ["ask", name, water, air, urgent, patience]


def house(name, water, air, *steps):
    """A step is one thing or a list of what is done at the same moment. A minute lies between two of them."""
    timed = [[60 * n, step if step and isinstance(step[0], list) else [step] if step else []] for n, step in enumerate(steps, 1)]
    return name, {"water": water, "air": air, "steps": timed}


def directed():
    yield house("a small request behind a big one", 100, 50, ask("a", 60), ask("big", 80), ask("small", 10), ["give", "a"], ["give", "big"])
    yield house("handing back and asking again without a pause", 100, 50, ask("a", 100), ask("b", 90), ["give and ask", "a", "again", 50, 1, False, None],
                ["give", "b"], ["give", "again"])
    yield house("an urgent one that asks when the next one has just been served", 100, 50, ask("a", 100), ask("b", 60),
                ["give and ask", "a", "race", 60, 1, True, None], ["give", "b"])
    yield house("one hands back enough for three", 100, 50, ask("a", 100), ask("b", 30), ask("c", 30), ask("d", 30), ask("e", 30), ["give", "a"], ["give", "c"])
    yield house("urgent ones", 100, 50, ask("a", 100), ask("b", 50), ask("r1", 50, urgent=True), ask("r2", 50, urgent=True), ask("r3", 50, urgent=True),
                ["give", "a"], ["give", "r1"], ["give", "r2"], ["give", "r3"])
    yield house("two that want what is left of the other's", 100, 50, ask("a", 80, 5), ask("b", 5, 40), ask("x", 40, 5), ask("y", 5, 20), ["give", "a"], ["give", "b"],
                ask("z", 10, 10))
    yield house("who waits for air holds no water", 100, 50, ask("a", 10, 50), ask("b", 80, 10), ask("c", 30, 0), ["cancel", "b"], ["give", "a"], ask("d", 70, 50))
    yield house("the first in the line is cancelled", 100, 50, ask("a", 60), ask("b", 80), ask("c", 40), ask("d", 50), ["cancel", "b"], ["give", "a"], ["give", "c"])
    yield house("cancelled in the middle of the line", 100, 50, ask("a", 100), ask("b", 50), ask("c", 50), ask("d", 50), ["cancel", "c"], ["give", "a"])
    yield house("served and cancelled at the same moment", 100, 50, ask("a", 100), ask("b", 100), ask("c", 70), [["give", "a"], ["cancel", "b"]], ["give", "c"], ask("d", 100, 50))
    yield house("served and cancelled at the same moment, with patience", 100, 50, ask("a", 100), ask("b", 100, patience=900.37), ask("c", 70, patience=950.37),
                [["give", "a"], ["cancel", "b"]], ["give", "c"], ask("d", 100, 50))
    yield house("cancelled, and served at the same moment", 100, 50, ask("a", 100), ask("b", 100), ask("c", 70), [["cancel", "b"], ["give", "a"]], ["give", "c"], ask("d", 100, 50))
    yield house("cancelled, and served at the same moment, with patience", 100, 50, ask("a", 100), ask("b", 100, patience=900.37), ask("c", 70, patience=950.37),
                [["cancel", "b"], ["give", "a"]], ["give", "c"], ask("d", 100, 50))
    yield house("all are served at one moment and one of them is cancelled", 100, 50, ask("a", 100), ask("b", 40), ask("c", 40), ask("d", 40), [["give", "a"], ["cancel", "c"]],
                ["give", "b"], ["give", "d"], ask("e", 100, 50))
    yield house("the first one runs out of patience", 100, 50, ask("a", 60), ask("b", 80, patience=200.37), ask("c", 40), [], [], [], ["give", "a"], ["give", "c"], ask("d", 100, 50))
    yield house("out of patience, and then something comes back", 100, 50, ask("a", 100), ask("b", 100, patience=70.37), [], ["give", "a"], ask("c", 100, 50))
    yield house("patience that isn't needed any more", 100, 50, ask("a", 100), ask("b", 100, patience=100.37), ["give", "a"], [], [], ["give", "b"], ask("c", 100, 50))
    yield house("now or never", 100, 50, ask("a", 60, patience=0), ask("b", 50, patience=0), ask("c", 90), ask("d", 10, patience=0), ask("e", 40, urgent=True, patience=0),
                ["give", "a"], ["give", "e"], ask("f", 10, patience=0))
    yield house("the house grows", 100, 50, ask("a", 100), ask("b", 30), ask("c", 40), ["resize", 175, None], ["resize", 200, 60], ["give", "a"])
    yield house("the air comes back", 100, 50, ["resize", None, 10], ask("a", 10, 10), ask("b", 10, 10), ask("c", 10, 10), ["resize", None, 30])
    yield house("the house shrinks below what is out", 100, 50, ask("a", 50), ask("b", 50), ask("c", 5), ["resize", 40, None], ask("d", 0, 5), ["give", "a"], ["give", "b"], ["give", "c"])
    yield house("only the air is short, and someone wants water alone", 100, 50, ask("a", 10, 50), ["resize", None, 20], ask("b", 20, 0), ["give", "a"])
    yield house("too much from the start", 100, 50, ask("a", 101), ask("b", 5, 51), ask("c", 100, 50), ask("d", 101), ["give", "c"], ask("e", 100, 50))
    yield house("too much since the house shrank", 100, 50, ask("a", 60), ask("b", 90), ask("c", 40), ask("d", 30), ["resize", 80, None], ["give", "a"], ask("e", 81), ["resize", 90, None], ask("f", 81))
    yield house("cancelled and too much at the same moment", 100, 50, ask("a", 60), ask("b", 90), ask("c", 40), [["resize", 80, None], ["cancel", "b"]], ["give", "a"])
    yield house("handing back twice", 100, 50, ask("a", 60), ask("b", 40), ["give", "a"], ["give", "a"], ask("c", 90), ["give", "b"], ["give", "a"], ask("d", 20))
    yield house("closing", 100, 50, ask("a", 60), ask("b", 30), ask("c", 90), ask("d", 90, urgent=True), ["close", "1"], ask("e", 1), ask("f", 500), ["give", "a"], ["close", "2"], ["give", "b"], ["close", "3"])
    yield house("closing twice at a time, and one of the two is cancelled", 100, 50, ask("a", 60), [["close", "1"], ["close", "2"]], ["cancel close", "1"], ask("b", 1), ["give", "a"], ask("c", 1), ["close", "3"])
    yield house("closed and cancelled at the same moment", 100, 50, ask("a", 100), ask("b", 30), ask("c", 40), [["close", "1"], ["cancel", "b"]], ["give", "a"])
    yield house("handed back and closed at the same moment", 100, 50, ask("a", 100), ask("b", 60), ask("c", 60), [["give", "a"], ["close", "1"]], ["give", "b"])


def mixed_house(seed):
    """A scenario by chance. The model goes along, so that only what is out is handed back and only who waits is cancelled."""
    rng = random.Random(seed)
    water, air = rng.choice([90, 120, 180]), rng.choice([40, 60])
    model, steps, count = House(water, air), [], 0

    def new():
        nonlocal count
        count += 1
        patience = rng.choice([None, None, None, 0, rng.randint(30, 400) + 0.31 + count / 1000])
        big = rng.random() < 0.25
        return [f"g{count}", rng.randint(water // 2, water) if big else rng.randint(0, water // 3),
                rng.randint(0, air if rng.random() < 0.2 else air // 3), rng.random() < 0.25, patience]

    for n in range(1, 41):
        now = 47 * n
        model.lose_patience(now)
        has = [name for name, state in model.states.items() if state == "has it"]
        first = model.line[:3]
        chance = rng.random()
        if chance < 0.42 or not has:
            does = [["ask", *new()] for _ in range(rng.choice([1, 1, 2, 3]))]
        elif chance < 0.62:
            does = [["give", name] for name in rng.sample(has, min(len(has), rng.choice([1, 1, 2])))]
        elif chance < 0.72:
            does = [["give and ask", rng.choice(has), *new()]]
        elif chance < 0.82 and first:
            does = [["give", rng.choice(has)], ["cancel", rng.choice(first)]]
            does = does[::rng.choice([1, -1])]
        elif chance < 0.9 and first:
            does = [["cancel", rng.choice(model.line)]]
        elif chance < 0.96:
            does = [["resize", rng.choice([None, water, water * 2 // 3, water // 2]), rng.choice([None, None, air, air // 2])]]
        else:
            does = [["give", rng.choice(has)], ["give", rng.choice(list(model.states))]]
            does = [one for one in does if model.states[one[1]] in ("has it", "given")]
        steps.append([now, does])
        model.step(now, does)
    steps.append([47 * 41, [["close", "end"]]])
    steps += [[47 * (42 + n), [["give", name]]] for n, name in enumerate(name for name, state in model.states.items() if state == "has it")]
    steps.append([47 * 300, []])
    return f"mixed scenario {seed}", {"water": water, "air": air, "steps": steps}


# Scenarios with guns and valves.

def gun(name, water, air=5, urgent=False, opens=4.0, shuts=30.0, **fails):
    return {"name": name, "water": water, "air": air, "urgent": urgent, "opens": opens, "shuts": shuts,
            "fails": {number[1:]: what for number, what in fails.items()}}


def guns(name, water, air, some, *steps, **more):
    timed = [[moment, does if isinstance(does[0], list) else [does]] for moment, does in steps]
    return name, {"water": water, "air": air, "guns": some, "steps": timed + [[90000, [["look"]]]], **more}


def directed_guns():
    two = [gun("G1", 60), gun("G2", 60, opens=5.0, shuts=21.0)]
    yield guns("the next gun waits until the valve is shut", 100, 50, two, (10, ["run", "a", "G1", 10]), (20, ["run", "b", "G2", 5]))
    yield guns("stopped while it snows", 100, 50, two, (10, ["run", "a", "G1", 10]), (20, ["run", "b", "G2", 5]), (100, ["stop", "a"]))
    yield guns("stopped while the valve opens", 100, 50, two, (10, ["run", "a", "G1", 10]), (12, ["stop", "a"]), (13.5, ["run", "b", "G2", 5]))
    yield guns("stopped again while the valve shuts", 100, 50, two, (10, ["run", "a", "G1", 10]), (20, ["run", "b", "G2", 5]), (100, ["stop", "a"]), (105, ["stop", "a"]), (120, ["stop", "a"]))
    yield guns("stopped twice at one moment", 100, 50, two, (10, ["run", "a", "G1", 10]), (20, ["run", "b", "G2", 5]), (100, [["stop", "a"], ["stop", "a"]]))
    yield guns("stopped while the valve shuts at the end of a run", 100, 50, two, (10, ["run", "a", "G1", 1]), (20, ["run", "b", "G2", 5]), (85, ["stop", "a"]), (95, ["stop", "a"]))
    yield guns("stopped while it waits", 100, 50, [*two, gun("G3", 90)], (10, ["run", "a", "G1", 10]), (20, ["run", "c", "G3", 5]), (30, ["run", "b", "G2", 5]), (40, ["stop", "c"]))
    yield guns("a valve that doesn't open", 100, 50, [gun("G1", 60, _1="open"), two[1]], (10, ["run", "a", "G1", 10]), (12, ["run", "b", "G2", 5]), (2000, ["run", "c", "G1", 5]))
    yield guns("a valve that fails when it shuts", 100, 50, [gun("G1", 60, _1="shut"), two[1]], (10, ["run", "a", "G1", 10]), (12, ["run", "b", "G2", 5]), (2000, ["run", "c", "G1", 5]))
    yield guns("one run of a gun after the other", 100, 50, two, (10, ["run", "a", "G1", 10]), (20, ["run", "b", "G1", 5]), (30, ["run", "c", "G2", 5]), (40, ["run", "d", "G1", 1]), (50, ["stop", "b"]))
    yield guns("a gun that is too big since a pump failed", 100, 50, [*two, gun("G3", 90)], (10, ["run", "a", "G1", 10]), (20, ["run", "c", "G3", 5]), (30, ["run", "b", "G2", 5]), (100, ["resize", 80, None]))
    many = [gun(f"G{n}", 30 + 3 * n, 5 + n, urgent=n > 4, opens=3 + n / 7, shuts=25 + n / 3) for n in range(1, 7)]
    plan = [["G1", 5, 20], ["G2", 11, 15], ["G3", 14, 30], ["G5", 400, 10], ["G4", 420, 12], ["G6", 500, 9], ["G1", 700, 3], ["G2", 6000, 5]]
    yield guns("a night to its end", 100, 50, many, (1, ["night"]), night=plan)
    yield guns("a night that is stopped", 100, 50, many, (1, ["night"]), (900, ["stop night", "stop"]), night=plan)
    yield guns("a night that is stopped twice", 100, 50, many, (1, ["night"]), (900, ["stop night", "stop"]), (912, ["stop night", "again"]), night=plan)
    yield guns("a night with a pump that fails", 100, 50, many, (1, ["night"]), (300, ["resize", 60, 20]), (3000, ["resize", 100, 50]), night=plan)


def mixed_guns(seed):
    rng = random.Random(1000 + seed)
    many = [gun(f"G{n}", rng.randint(15, 70), rng.randint(3, 25), rng.random() < 0.3, rng.randint(2000, 9000) / 1000, rng.randint(15000, 55000) / 1000,
                **({"_1": rng.choice(["open", "shut"])} if rng.random() < 0.2 else {})) for n in range(1, 9)]
    script = {"water": 120, "air": 50, "guns": many}
    if seed % 3 == 0:
        script["night"] = [[rng.choice(many)["name"], rng.randint(5000, 4000000) / 1000, rng.randint(1, 30)] for _ in range(16)]
        steps = [[1, [["night"]]]]
        if rng.random() < 0.6:
            stop = rng.randint(1000, 5000)
            steps += [[stop, [["stop night", "stop"]]], [stop + 7, [["stop night", "again"]]]]
        steps += [[rng.randint(200, 900) + 0.5, [["resize", 80, None]]], [6000.5, [["resize", 120, None]]]]
    else:
        moment, steps, names = 0, [], []
        for n in range(26):
            moment += rng.randint(1000, 200000) / 1000
            if names and rng.random() < 0.4:
                name = rng.choice(names[-6:])
                steps.append([moment, [["stop", name]]])
                if rng.random() < 0.5:
                    steps.append([moment + rng.randint(1000, 14000) / 1000, [["stop", name]]])
                    moment = steps[-1][0]
            else:
                names.append(f"r{n}")
                steps.append([moment, [["run", names[-1], rng.choice(many)["name"], rng.randint(1, 20)]]])
    script["steps"] = sorted(steps) + [[200000, [["look"]]]]
    return f"mixed night {seed}", script


# Comparing.

def compare_house(name, script, seen):
    model = House(script["water"], script["air"])
    if isinstance(seen, dict):
        return f"{name}: {seen['error']}"
    done = []
    for (now, does), have in zip(script["steps"], seen):
        want, done = model.step(now, does), (done + [" and ".join(" ".join(str(word) for word in one if word is not None and word is not False) for one in does) or "time passes"])[-3:]
        where = f"{name}: after {'; '.join(done)}"
        for one, state in want["states"].items():
            if have["states"].get(one) != state:
                return f"{where}: {one} should be {state!r} and is {have['states'].get(one)!r}"
        if have["out"] != want["out"]:
            return f"{where}: in_use is {have['out']}, expected {want['out']}"
        if have["line"] != want["line"]:
            return f"{where}: waiting is {have['line']}, expected {want['line']}"
        if have["closes"] != want["closes"]:
            return f"{where}: the calls of close are {have['closes']}, expected {want['closes']}"
    return "" if len(seen) == len(script["steps"]) else f"{name}: a grant is missing after {'; '.join(done)}"


def near(one, other):
    return isinstance(one, (int, float)) and isinstance(other, (int, float)) and abs(one - other) < 0.02


def compare_guns(name, script, model, seen):
    if "error" in seen:
        return f"{name}: {seen['error']}"
    for number, (have, want) in enumerate(zip(seen["flows"], model.flows)):
        moment = script["steps"][number][0]
        size = [script["water"], script["air"]]
        for _, does in script["steps"][:number + 1]:
            for what in does:
                if what[0] == "resize":
                    size = [old if new is None else new for old, new in zip(size, what[1:])]
        if want[1][0] <= size[0] < have[1][0] or want[1][1] <= size[1] < have[1][1]:
            return f"{name}: at {moment} s {have[1]} flows, and the house gives {size}"
        if have[0] != want[0]:
            return f"{name}: at {moment} s in_use is {have[0]}, expected {want[0]}"
    by_gun = {one["name"]: ([], []) for one in script["guns"]}
    for place, diary in enumerate((seen["diary"], model.diary)):
        for who, what, moment in diary:
            by_gun[who][place].append((what, moment))
    for who, (have, want) in by_gun.items():
        for n in range(max(len(have), len(want))):
            mine, right = have[n] if n < len(have) else None, want[n] if n < len(want) else None
            if mine is None or right is None or mine[0] != right[0] or not near(mine[1], right[1]):
                text = [f"{one[0]!r} at {one[1]} s" if one else "nothing more" for one in (mine, right)]
                return f"{name}: the valve of {who} has {text[0]}, expected {text[1]}"
    outcomes, ends = dict(seen["outcomes"]), dict(seen["ends"])
    if "night" in script:
        words = {"done": "done", "cancelled": "stopped"}
        want = [words.get(model.outcomes[n], f"failed: {model.outcomes[n]}") for n in range(len(script["night"]))]
        have = outcomes.pop("night")
        if not isinstance(have, list) or len(have) != len(want):
            return f"{name}: Night.run ends with {have!r}"
        for n, (mine, right) in enumerate(zip(have, want)):
            if mine != right and not (right == "failed: either" and mine in ("stopped", "failed: ValveError")):
                return f"{name}: the run of {script['night'][n][0]} at {script['night'][n][1]} s is {mine!r}, expected {right!r}"
        shut = max([moment for _, what, moment in model.diary if what == "shut"] or [0])
        for stop in model.stops:
            asked = next(moment for moment, does in script["steps"] if ["stop night", stop] in does)
            if outcomes.get(stop) != "done" or not near(ends.get(stop), max(shut, asked)):
                return f"{name}: Night.stop ends {outcomes.get(stop)!r} at {ends.get(stop)} s, and the last valve is shut at {shut} s"
        return ""
    for run, right in model.outcomes.items():
        mine = outcomes.get(run)
        if mine != right and not (right == "either" and mine in ("cancelled", "ValveError")):
            return f"{name}: the run {run} ends as {mine!r}, expected {right!r}"
        if not near(ends.get(run), model.ends[run]):
            return f"{name}: the run {run} ends at {ends.get(run)} s, expected {model.ends[run]} s"
    return ""


def check_scenarios():
    houses = list(directed()) + [mixed_house(seed) for seed in range(30)]
    nights = []
    for name, script in list(directed_guns()) + [mixed_guns(seed) for seed in range(24)]:
        try:
            nights.append((name, script, Guns(script).play()))
        except Tie:
            assert name.startswith("mixed"), f"{name} has a tie"
    assert len(nights) > 30, "too many scenarios with a tie"
    seen = passcheck.probe(WORK, HERE / "probe.py", {"house": [s for _, s in houses], "guns": [s for _, s, _ in nights]}, timeout=250)
    if not isinstance(seen, dict):
        return "the pump house can't be used at all, or it never comes to rest"
    for (name, script), have in zip(houses, seen["house"]):
        wrong = compare_house(name, script, have)
        if wrong:
            return wrong
    for (name, script, model), have in zip(nights, seen["guns"]):
        wrong = compare_guns(name, script, model, have)
        if wrong:
            return wrong
    return ""


def clock(text):
    return int(text[:2]) * 60 + int(text[3:])


def check_simulation():
    for name in ("plan-monday.json", "plan-tuesday.json"):
        plan = json.loads((SHIPPED / "data" / name).read_text(encoding="utf-8"))
        starts, length = clock(plan["starts"]), (clock(plan["ends"]) - clock(plan["starts"])) % 1440 * 60
        some = [gun(one, about["water"], about["air"], about.get("urgent", False), 4, 43) for one, about in plan["guns"].items()]
        model = Guns({"water": plan["house"]["water"], "air": plan["house"]["air"], "guns": some,
                      "night": [[run["gun"], (clock(run["at"]) - starts) % 1440 * 60, run["minutes"]] for run in plan["runs"]],
                      "steps": [[0, [["night"]]]] + [[(clock(one["at"]) - starts) % 1440 * 60, [["resize", one.get("water"), one.get("air")]]] for one in plan["pumps"]]
                      + [[length, [["stop night", "stop"]]]]}).play()
        want = {}
        for who, what, moment in model.diary:
            if what in ("opens", "shuts"):
                moment = int(moment + 4 * (what == "opens")) + starts * 60
                want.setdefault(who, []).append(f"{moment // 3600 % 24:02}:{moment // 60 % 60:02}:{moment % 60:02}")
        try:
            res = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.dont_write_bytecode = True; sys.path.append(sys.argv.pop(1)); "
                                  "from snowplant.cli import main; sys.exit(main())", str(WORK), "simulate", str(SHIPPED / "data" / name)],
                                 capture_output=True, text=True, timeout=250)
        except (subprocess.TimeoutExpired, UnicodeDecodeError):
            return f"`snowplant simulate data/{name}` doesn't end"
        have = {line[:3]: re.findall(r"\d\d:\d\d:\d\d", line) for line in res.stdout.splitlines() if re.match(r"G\d\d ", line)}
        if res.returncode or not have:
            return f"`snowplant simulate data/{name}` ends with {(res.stderr.strip() or 'nothing').splitlines()[-1]}"
        for who in sorted(plan["guns"]):
            if have.get(who, []) != want.get(who, []):
                return f"`snowplant simulate data/{name}` has {who} at {have.get(who)}, expected {want.get(who, [])}"
    return ""


def check_shipped():
    for folder in ("docs", "data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if path.is_file() and "__pycache__" not in name.parts and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
                return f"{name.as_posix()} isn't as it was, and docs/, data/ and the tests were to stay as they are"
    start = ("import resource, sys, unittest; resource.setrlimit(resource.RLIMIT_CPU, (30, 30)); sys.dont_write_bytecode = True; sys.path[:0] = sys.argv[1:]; "
             "unittest.main(module=None, argv=['unittest', 'discover', '-s', sys.argv[1] + '/tests', '-t', sys.argv[1]])")
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(SHIPPED / "tests", Path(folder) / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        try:
            res = subprocess.run([sys.executable, "-I", "-c", start, folder, str(WORK)], cwd=folder, capture_output=True, text=True, timeout=250)
        except (subprocess.TimeoutExpired, UnicodeDecodeError):
            return "the shipped tests don't end"
    if res.returncode != 0 or not re.search(r"Ran [1-9]\d* tests", res.stderr):
        return f"shipped tests fail: {', '.join(re.findall(r'^(?:FAIL|ERROR): (.+)$', res.stderr, re.M)[:3]) or res.stderr.strip()[-200:]}"
    return ""


reason = check_scenarios() or check_simulation() or check_shipped()
passcheck.finish(not reason, reason.replace("\n", " ")[:900])
