"""Pass when the lanes keep docs/lanes.md in every row of steps below, in many orders of events for each, when nothing that was
shipped is changed but tideway/lanes.py, when the shipped tests pass, and when there are tests in tests/test_lanes_together.py.

drive.py runs the rows. It stands in for threads, locks and time: one thread runs at a time, a seed decides which, so the same
seed always brings the same order of events. Every row is run once with threads that go on until they have to wait, and then with
seeds that let them take turns between any two instructions. After each step the rig tells what is to be seen when all have come to
rest. Lanes, below, works out from docs/lanes.md what may be seen then: one thing after most steps, several after steps that
happen at the same moment, since the page leaves open which one comes first. It never reaches the work's process."""
import importlib.util
import itertools
import random
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
OPEN = ("tideway/lanes.py", "README.md", "docs/architecture.md")  # what a change of the lanes may touch, besides new files
USUAL = {"workers": 2, "room": 3, "pause": 30, "tries": 3}


# What the page makes of a row of steps.

class Lanes:
    """Lanes at rest. Nothing in it is ever changed in place, so that copies can share what they hold."""

    def __init__(self, workers, room, pause, tries):
        self.workers, self.room, self.pause, self.tries = workers, room, pause, tries
        self.now = self.number = 0
        self.waits = {}  # buoy -> ((number, message, tries left), ...)
        self.handled = {}  # buoy -> the one that is being handled
        self.line, self.holds, self.callers, self.flushes, self.closers = (), (), (), (), ()
        self.closed = self.dropping = False
        self.dropped, self.failed, self.calls = (), (), {}

    def but(self, **changes):
        new = Lanes.__new__(Lanes)
        new.__dict__ = {**self.__dict__, **changes}
        return new

    def key(self):
        return repr([(name, sorted(value.items()) if isinstance(value, dict) else value) for name, value in sorted(self.__dict__.items())])

    @property
    def waiting(self):
        return sum(map(len, self.waits.values()))

    def seen(self):
        return {"handled": sorted(one[1] for one in self.handled.values()), "waiting": self.waiting,
                "failed": [[buoy, message, message] for buoy, message in self.failed]}

    def told(self, name, what):
        return self.but(calls={**self.calls, name: what})

    # Single events.

    def take(self, name, buoy, message):
        new = self.told(name, "taken").but(number=self.number + 1)
        one = self.number + 1, message, self.tries
        if self.dropping:
            return new.but(dropped=tuple(sorted((*self.dropped, (*one[:2], buoy)))))
        alone = not self.waits.get(buoy) and buoy not in self.handled
        return new.but(waits={**self.waits, buoy: (*self.waits.get(buoy, ()), one)}, line=(*self.line, buoy) if alone else self.line)

    def gone(self, number, dropped=False):
        """A message is done or dropped, which the flushes hear of."""
        new, left = self, []
        for name, numbers, until in self.flushes:
            rest = numbers - {number}
            if number in numbers and (dropped or not rest):
                new = new.told(name, repr(not dropped))
            else:
                left.append((name, rest, until))
        return new.but(flushes=tuple(left))

    def end(self, message, how):
        buoy, one = next((buoy, one) for buoy, one in self.handled.items() if one[1] == message)
        number, _, left = one
        new = self.but(handled={name: value for name, value in self.handled.items() if name != buoy})
        if how == "ok" or left == 1:
            new = new.gone(number)
            if how != "ok":
                new = new.but(failed=(*new.failed, (buoy, message)))
        elif new.dropping:
            return new.but(dropped=tuple(sorted((*new.dropped, (number, message, buoy))))).gone(number, dropped=True)
        else:
            new = new.but(waits={**new.waits, buoy: ((number, message, left - 1), *new.waits.get(buoy, ()))})
            if not new.closed:
                return new.but(holds=tuple(sorted((*new.holds, (new.now + new.pause, buoy)))))
        return new.but(line=(*new.line, buoy)) if new.waits.get(buoy) else new

    def do(self, step):
        """All that one step may come to, before anything follows from it."""
        what, name = step["do"], step.get("name")
        if what == "end":
            return [self.end(step["message"], step["how"])]
        if what == "hold over":
            return [self.but(holds=tuple(one for one in self.holds if one != step["hold"]), line=(*self.line, step["hold"][1]))] if step["hold"] in self.holds else [self]
        if what == "time over":
            if any(one[0] == name for one in self.callers):
                return [self.but(callers=tuple(one for one in self.callers if one[0] != name)).told(name, "Full")]
            if any(one[0] == name for one in self.flushes):
                return [self.but(flushes=tuple(one for one in self.flushes if one[0] != name)).told(name, "False")]
            return [self]
        until = None if step.get("timeout") is None else self.now + step["timeout"]
        if what == "put":
            if step.get("inside"):
                return [self.take(name, step["buoy"], step["message"])]
            if self.closed:
                return [self.told(name, "Closed")]
            if not self.callers and self.waiting < self.room:
                return [self.take(name, step["buoy"], step["message"])]
            if step.get("timeout") == 0:
                return [self.told(name, "Full")]
            return [self.but(callers=(*self.callers, (name, step["buoy"], step["message"], until))).told(name, "waits")]
        if step.get("inside"):
            return [self.told(name, "RuntimeError")]
        if what == "flush":
            numbers = frozenset(one[0] for one in (*self.handled.values(), *itertools.chain(*self.waits.values())))
            if not numbers or step.get("timeout") == 0:
                return [self.told(name, repr(not numbers))]
            return [self.but(flushes=(*self.flushes, (name, numbers, until))).told(name, "waits")]
        new = self.but(closed=True, closers=(*self.closers, (name, bool(step.get("drop"))))).told(name, "waits")
        for caller in self.callers:
            new = new.told(caller[0], "Closed")
        new = new.but(callers=(), holds=())
        if not step.get("drop"):
            # The page doesn't say in which order pauses end that end together.
            return [new.but(line=(*new.line, *order)) for order in itertools.permutations([buoy for _, buoy in self.holds])]
        away = [(number, message, buoy) for buoy, ones in self.waits.items() for number, message, _ in ones]
        new = new.but(dropping=True, waits={}, line=(), dropped=tuple(sorted((*self.dropped, *away))))
        for number, _, _ in away:
            new = new.gone(number, dropped=True)
        return [new]

    def follows(self):
        """What may happen by itself now."""
        for until, buoy in self.holds:
            if until <= self.now:  # a pause of 0 seconds
                yield self.but(holds=tuple(one for one in self.holds if one != (until, buoy)), line=(*self.line, buoy))
        if self.line and len(self.handled) < self.workers:
            buoy = self.line[0]
            first, *rest = self.waits[buoy]
            yield self.but(line=self.line[1:], waits={**self.waits, buoy: tuple(rest)}, handled={**self.handled, buoy: first})
        if self.callers and self.waiting < self.room:
            name, buoy, message, _ = self.callers[0]
            yield self.but(callers=self.callers[1:]).take(name, buoy, message)

    def rest(self):
        if self.closed and not self.handled and not self.waiting and self.closers:
            new = self
            for name, drop in self.closers:
                new = new.told(name, [f"{buoy} {message}" for _, message, buoy in self.dropped] if drop else [])
            return new.but(closers=())
        return self


def together(lanes, steps):
    """All that can be when these steps, and what follows from them, come in any order. The steps are a tuple."""
    found, seen, todo = {}, set(), [(lanes, tuple(steps))]
    while todo:
        now, left = todo.pop()
        mark = now.key(), tuple(map(repr, left))
        if mark in seen:
            continue
        seen.add(mark)
        more = [(new, left) for new in now.follows()]
        for n, step in enumerate(left):
            more += [(new, left[:n] + left[n + 1:]) for new in now.do(step)]
        if not more:
            now = now.rest()
            found[now.key()] = now
        todo += more
    return list(found.values())


def alarms(lanes):
    """What time brings: (when, step)."""
    yield from ((until, {"do": "hold over", "hold": (until, buoy)}) for until, buoy in lanes.holds)
    yield from ((until, {"do": "time over", "name": name}) for name, _, _, until in lanes.callers if until is not None)
    yield from ((until, {"do": "time over", "name": name}) for name, _, until in lanes.flushes if until is not None)


def after(lanes, step):
    """All that can be at rest after a step."""
    steps = step["at once"] if step["do"] == "race" else [step]
    end = lanes.now + sum(one["seconds"] for one in steps if one["do"] == "time")
    others, now = [one for one in steps if one["do"] != "time"], [lanes]
    if end > lanes.now:
        now = []
        todo = [lanes]
        while todo:
            one = todo.pop()
            due = min((when for when, _ in alarms(one) if when < end or when == end and not others), default=None)
            if due is None:
                now.append(one.but(now=end))
            else:
                todo += together(one.but(now=due), [what for when, what in alarms(one) if when == due])
    found = {}
    for one in now:
        for new in together(one, [*others, *(what for when, what in alarms(one) if when == end)]) if others else [one]:
            found[new.key()] = new
    return list(found.values())


# Rows of steps. A step is written like this:
#   a>KB4         somebody puts the message a for KB4       a>KB4 @5   with a timeout of 5 seconds
#   a ok, a fails `handle` comes to its end with a          a: x>KB4   it puts x while it handles a, and goes on
#   flush f @9    somebody flushes                          +2.5       time goes by
#   close c, drop d                                         one & other   both at the same moment

def read(text, count):
    parts = text.split(" & ")
    if len(parts) > 1:
        return {"do": "race", "at once": [read(part, count) for part in parts], "text": text}
    step, words = {"text": text}, text
    if text.startswith("+"):
        return {**step, "do": "time", "seconds": float(text)}
    if ": " in words:
        step["inside"], words = words.split(": ")
    if " @" in words:
        words, timeout = words.split(" @")
        step["timeout"] = float(timeout)
    if "/" in words:
        step["lanes"], words = words.split("/")
    if ">" in words:
        message, buoy = words.split(">")
        return {**step, "do": "put", "name": f"put {message} {next(count)}", "message": message, "buoy": buoy}
    first, second = words.split()
    if first in ("flush", "close", "drop"):
        return {**step, "do": "close" if first == "drop" else first, "name": second, "drop": first == "drop"}
    return {**step, "do": "end", "message": first, "how": second}


def row(name, steps, **settings):
    count = itertools.count()
    more = settings.pop("lanes", {})
    return {"name": name, "lanes": {"main": {**USUAL, **settings}, **{key: {**USUAL, **value} for key, value in more.items()}},
            "steps": [read(text.strip(), count) for text in steps.split(",")]}


def directed():
    yield row("the messages of a buoy come one after the other", "a>KB4, b>KB4, c>KB4, a ok, b ok, c ok")
    yield row("as many buoys at a time as there are workers", "a>KB4, b>SR2, c>TN1, d>WH7, e>GR2, b ok, c ok, a ok, d ok, e ok", workers=3, room=9)
    yield row("the buoys take turns", "a>KB4, b>KB4, c>KB4, d>SR2, e>SR2, f>WH7, a ok, d ok, f ok, b ok, e ok, c ok", workers=1, room=9)
    yield row("a buoy that comes back goes to the end of the line", "a>KB4, b>SR2, c>TN1, a ok, d>KB4, e>SR2, b ok, c ok, d ok, e ok", workers=1, room=9)
    yield row("no more than there is room for", "a>KB4, b>KB4, c>SR2, d>SR2, e>WH7, f>KB4, a ok, c ok, b ok, d ok, e ok, f ok", workers=1, room=2)
    yield row("a message needs room even when a worker is free", "a>KB4, b>KB4, c>SR2, a ok, c ok, b ok", workers=2, room=1)
    yield row("a put with a timeout", "a>KB4, b>KB4, c>KB4 @5, +4.75, +0.5, a ok, b ok", workers=1, room=1)
    yield row("a put with a timeout that gets room in time", "a>KB4, b>KB4, c>KB4 @5, +4.75, a ok, +10, b ok, c ok", workers=1, room=1)
    yield row("a put that doesn't wait", "a>KB4, b>KB4 @0, c>KB4 @0, a ok, d>KB4 @0, b ok, d ok", workers=1, room=1)
    yield row("whoever gives up doesn't use up the room", "a>KB4, b>KB4, c>SR2 @5, d>WH7, e>TN1, +5.25, a ok, b ok, d ok, e ok", workers=1, room=1)
    yield row("room just as the time is over", "a>KB4, b>KB4, c>SR2 @5, d>WH7, e>TN1, +5 & a ok, +0.25, f>GR2 @20", workers=1, room=1)
    yield row("room just as the time of two is over", "a>KB4, b>SR2, c>KB4, d>SR2, e>WH7 @5, f>TN1 @5, g>GR2, +5 & a ok & b ok, +1", workers=2, room=2)
    yield row("a put mustn't overtake those that wait", "a>KB4, b>KB4, c>SR2, d>WH7, a ok & e>TN1, b ok", workers=1, room=1)
    yield row("several put at once", "a>KB4 & b>KB4 & c>SR2, a ok & c ok, d>WH7 & e>WH7, +1", workers=2, room=9)
    yield row("a message that fails is tried again", "a>KB4, b>KB4, c>SR2, a fails, c ok, +29.75, +0.5, a fails, +29.75, +0.5, a ok, b ok", workers=1)
    yield row("the last try", "a>KB4, b>KB4, a fails, +31, a fails, +31, a fails, b ok, c>KB4, c ok", workers=1)
    yield row("a single try", "a>KB4, b>KB4, a fails, b fails, +100", workers=1, tries=1)
    yield row("after its pause a buoy goes to the end of the line", "a>KB4, a fails, b>SR2, c>TN1, d>WH7, +31, b ok, c ok, d ok, a ok", workers=1, room=9)
    yield row("a buoy joins the line when its pause is over, not when a worker looks", "a>KB4, a fails, b>SR2, +31, c>TN1, b ok, a ok, c ok", workers=1)
    yield row("no pause at all", "a>KB4, b>SR2, a fails, b ok, +0.25, a ok", workers=1, pause=0)
    yield row("what waits for another try needs room", "a>KB4, b>SR2, c>TN1, a fails, b ok, +31, a ok, c ok", workers=1, room=1)
    yield row("what waits for another try comes back without room", "a>KB4, b>SR2, c>TN1, d>WH7, a fails, b ok, +31, c ok, a ok, d ok", workers=1, room=1)
    yield row("two pauses", "a>KB4, b>SR2, a fails, +10, b fails, c>KB4, d>SR2, +20.25, +10, a ok, b ok, c ok, d ok", workers=2)
    yield row("two pauses that end together", "a>KB4, b>SR2, a fails & b fails, +31, a ok, b ok", workers=2)
    yield row("a pause ends while one of two is free", "a>KB4, a fails, b>SR2, b ok, c>TN1, +31, a ok, c ok", workers=2)
    yield row("a pause ends while one of three is free", "a>KB4, b>SR2, c>TN1, a fails, b ok, c ok, d>WH7, e>GR2, +31, a ok, d ok, e ok", workers=3)
    yield row("handle puts without room", "a>KB4, b>KB4, a: x>KB4, a: y>SR2, a ok, y ok, b ok, x ok", workers=1, room=1)
    yield row("handle puts, and others have to wait longer", "a>KB4, b>SR2, c>TN1, a: x>KB4, a: y>WH7, a ok, b ok, x ok, y ok, c ok", workers=1, room=1)
    yield row("handle puts and fails", "a>KB4, a: x>KB4, a fails, +31, a: y>KB4, a ok, x ok, y ok", workers=1, room=1)
    yield row("handle puts into other lanes", "a>KB4, b>KB4, first/m>SR2, m: main/x>SR2, m: main/y>WH7 @5, a ok, +6, first/n>SR2, x ok, b ok, m ok",
              workers=1, room=1, lanes={"first": {"workers": 1}})
    yield row("handle flushes other lanes", "a>KB4, first/m>SR2, m: main/flush f, a ok, m: first/flush g, m ok", lanes={"first": {"workers": 1}})
    yield row("flush", "a>KB4, b>KB4, c>SR2, flush f, d>TN1, a ok, c ok, b ok, d ok", workers=2, room=9)
    yield row("flush with nothing to wait for", "flush f, a>KB4, a ok, flush g, flush h @0", workers=2)
    yield row("flush with a timeout", "a>KB4, flush f @5, flush g @20, flush h @0, +4.75, +0.5, a ok, +30", workers=2)
    yield row("flush waits for further tries", "a>KB4, a fails, flush f, b>SR2, b ok, +31, a fails, +31, a fails", workers=2)
    yield row("flush waits for what handle has put", "a>KB4, a: x>SR2, flush f, a: y>SR2, a ok, x ok, y ok", workers=1)
    yield row("flush doesn't wait for what has no room yet", "a>KB4, b>KB4, c>KB4, flush f, a ok, b ok, c ok", workers=1, room=1)
    yield row("two that flush", "a>KB4, flush f, b>SR2, flush g, b ok, c>TN1, a ok, c ok", workers=2)
    yield row("the same message twice", "a>KB4, a>KB4, flush f, a>SR2, a ok, a ok, a ok", workers=1, room=9)
    yield row("flush and close in handle", "a>KB4, a: flush f, a: close c, b>SR2, a ok, b ok", workers=2)
    yield row("close", "a>KB4, b>KB4, c>SR2, close c1, d>KB4, a ok, c ok, b ok, e>KB4 @5", workers=1, room=9)
    yield row("close with nothing to do", "close c1, a>KB4, close c2, flush f, drop d", workers=2)
    yield row("close while some wait for room", "a>KB4, b>KB4, c>KB4, d>SR2 @50, close c1, a ok, b ok", workers=1, room=1)
    yield row("handle puts while the lanes are being closed", "a>KB4, close c1, a: x>SR2, a ok, x: y>KB4, x ok, y ok", workers=1, room=1)
    yield row("handle puts for a worker that is free at the end", "a>KB4, close c1, a: x>SR2, x ok, a: y>TN1, a ok, y ok", workers=2)
    yield row("nobody waits for a pause at the end", "a>KB4, b>KB4, a fails, close c1, a fails, a fails, b fails, b ok", workers=1)
    yield row("pauses end when the lanes are being closed", "a>KB4, b>SR2, c>TN1, a fails, +5, b fails, +5, close c1, c ok, +30, a ok, b ok", workers=3)
    yield row("a failure at the end goes to the end of the line", "a>KB4, b>SR2, close c1, a fails, b ok, a ok", workers=1)
    yield row("close twice", "a>KB4, close c1, close c2, a ok, close c3", workers=1)
    yield row("drop", "a>KB4, b>SR2, c>KB4, e>WH7, f>SR2, drop d, g>KB4, a ok, b ok", workers=2, room=9)
    yield row("drop keeps to the order in which messages were taken", "a>KB4, b>SR2, c>TN1, d>KB4, a fails, e>SR2, f>TN1, +31, a: x>KB4, a fails, drop d1, b ok, c ok", workers=3, room=9)
    yield row("what fails after a drop", "a>KB4, b>SR2, c>TN1, drop d, b: x>SR2, b fails, a ok, c ok", workers=3, room=9)
    yield row("the last try after a drop", "a>KB4, b>SR2, drop d, a fails, b fails", workers=2, tries=1)
    yield row("drop while some wait for room", "a>KB4, b>KB4, c>KB4, drop d, a ok", workers=1, room=1)
    yield row("flush hears of a drop", "a>KB4, flush f, b>KB4, flush g, drop d, a ok, flush h", workers=1)
    yield row("flush hears of a drop later", "a>KB4, flush f, drop d, a fails", workers=1)
    yield row("drop after close", "a>KB4, b>KB4, c>SR2, close c1, drop d, a ok", workers=1)
    yield row("drop after close, with a pause that is over", "a>KB4, b>KB4, a fails, c>SR2, close c1, c ok, drop d, a ok", workers=1)
    yield row("two workers become free at once", "a>KB4, b>SR2, c>TN1, d>WH7, e>GR2, a ok & b ok, c ok & d ok, e ok", workers=2, room=9)
    yield row("a buoy goes on as others end", "a>KB4, b>SR2, c>KB4, d>SR2, e>TN1, a ok & b ok, +1", workers=2, room=9)
    yield row("the last message ends as somebody flushes", "a>KB4, a ok & flush f, b>KB4, b ok & flush g & c>SR2, c ok", workers=2)
    yield row("the last message ends as somebody closes", "a>KB4, a ok & close c1, b>KB4", workers=2)
    yield row("a message fails as somebody closes", "a>KB4, b>KB4, a fails & close c1, +0.25, a ok, b ok", workers=1)
    yield row("a message fails as somebody drops", "a>KB4, b>KB4, c>SR2, a fails & drop d, +0.25", workers=1)
    yield row("somebody puts as somebody closes", "a>KB4, b>SR2 & close c1, a ok", workers=1)
    yield row("somebody gets room as somebody closes", "a>KB4, b>KB4, c>KB4, a ok & close c1, b ok", workers=1, room=1)
    yield row("a pause ends as somebody closes", "a>KB4, a fails, b>KB4, +30 & close c1, a ok, b ok", workers=1)
    yield row("a pause ends as somebody drops", "a>KB4, a fails, b>KB4, +30 & drop d, +1", workers=1)
    yield row("a pause ends as a worker becomes free", "a>KB4, a fails, b>SR2, c>TN1, +30 & b ok, +1", workers=1)
    yield row("flush has waited long enough as the last one ends", "a>KB4, flush f @5, +5 & a ok, +1", workers=1)
    yield row("two that close at once", "a>KB4, b>SR2, close c1 & close c2, a ok & b ok", workers=2)
    yield row("handle puts as the lanes are closed", "a>KB4, a: x>SR2 & close c1, a ok, x ok", workers=1, room=1)
    yield row("handle puts as the others are dropped", "a>KB4, b>TN1, a: x>SR2 & drop d, a ok", workers=1, room=1)
    yield row("nothing to do for an hour", "+3600, a>KB4, a fails, b>SR2, b ok, +31, a ok, +3600, c>TN1, +3600, c ok, close c1, +3600", workers=2)


def drawn(seed):
    """A row that a seed draws. A message is only told to end when it's being handled whatever came first."""
    dice, names = random.Random(7000 + seed), iter(f"m{n}" for n in itertools.count(1))
    settings = {"workers": dice.randint(1, 3), "room": dice.randint(1, 4), "pause": dice.choice((0, 7.5, 30)), "tries": dice.randint(1, 3)}
    buoys, count = ["KB4", "SR2", "TN1", "WH7", "GR2"][:dice.randint(2, 5)], itertools.count()
    may, steps, closed, flushes, dropped = [Lanes(**settings)], [], 0, 0, False

    def one(used):
        nonlocal closed, flushes, dropped
        ending = [message for message in may[0].seen()["handled"] if message not in used and all(message in other.seen()["handled"] for other in may)]
        what = dice.random()
        if ending and what < 0.42:
            message = dice.choice(ending)
            used.add(message)
            if dice.random() < 0.15:
                return f"{message}: {next(names)}>{dice.choice(buoys)}"
            return f"{message} {'fails' if dice.random() < 0.3 else 'ok'}"
        if what < 0.82:
            timeout = dice.choice(("", "", " @4.5", " @11"))
            return f"{next(names)}>{dice.choice(buoys)}{timeout}"
        if what < 0.92:
            flushes += 1
            return f"flush f{flushes}" + dice.choice(("", " @12.75"))
        if len(steps) > 14 and closed < 2:
            closed += 1
            if not dropped and (closed == 2 or dice.random() < 0.4):
                dropped = True
                return f"drop d{closed}"
            return f"close c{closed}"
        return f"+{dice.choice((0.25, 3.75, 7.75, 14, 30.25))}"

    while len(steps) < 26:
        texts, used = [], set()
        for _ in range(dice.choice((1, 1, 1, 2, 3)) if len(may) < 5 else 1):
            text = one(used)
            if not text.startswith("+") or not texts:
                texts.append(text)
        if texts[0].startswith("+"):
            texts = texts[:1]
        step = read(" & ".join(texts), count)
        now = {new.key(): new for state in may for new in after(state, step)}
        if len(now) > 40:
            continue
        may = list(now.values())
        steps.append(step)
    return {"name": f"row {seed + 1} of those that a seed draws", "lanes": {"main": settings}, "steps": steps}


# The verdict.

def judge(job, told):
    """What is wrong with one run of a row, or nothing."""
    may = {name: [Lanes(**settings)] for name, settings in job["lanes"].items()}
    so_far = []
    for step, seen in itertools.zip_longest(job["steps"], told["seen"]):
        if seen is None:
            return f"{job['name']}: after {'; '.join(so_far) or 'nothing'}: {', '.join(told['wrong']) or 'it stops'}"
        so_far.append(step["text"])
        if told["wrong"] and len(so_far) == len(told["seen"]):
            return f"{job['name']}: after {'; '.join(so_far)}: {', '.join(told['wrong'])}"
        parts = step["at once"] if step["do"] == "race" else [step]
        quiet = True
        for name, states in may.items():
            mine = [part for part in parts if part.get("lanes", "main") == name and not part.get("inside") or part["do"] == "time"
                    or part["do"] == "end" and any(part["message"] in state.seen()["handled"] for state in states)
                    or part.get("inside") and part.get("lanes", "main") == name]
            mine = [part for part in mine if part["do"] != "end" or any(part["message"] in state.seen()["handled"] for state in states)]
            own = [{**part, "inside": None} if part.get("inside") and not any(part["inside"] in state.seen()["handled"] for state in states) else part for part in mine]
            quiet = quiet and not any(list(alarms(state)) for state in states)
            now = {new.key(): new for state in states for new in (after(state, {"do": "race", "at once": own}) if own else [state])}
            fits = [state for state in now.values() if state.seen() == seen["lanes"][name] and all(seen["calls"].get(call) == end for call, end in state.calls.items())]
            if not fits:
                return f"{job['name']}: {tell(name, so_far, seen, list(now.values()))}"
            may[name] = fits
        if quiet and seen["alarms"]:
            return f"{job['name']}: after {'; '.join(so_far)}: a thread wakes up {seen['alarms']} times though there is nothing to do"
        if seen["threads"] and all(state.closed and not state.closers for states in may.values() for state in states):
            return f"{job['name']}: after {'; '.join(so_far)}: close has returned, and {seen['threads']} threads of the lanes are still there"
    return f"{job['name']}: at the end: {', '.join(told['wrong'])}" if told["wrong"] else ""


def tell(name, so_far, seen, states):
    """How what was seen differs from what may be."""
    state, got = states[0], seen["lanes"][name]
    others = " (or something else, for the order is open)" if len(states) > 1 else ""
    what = []
    for part, one in state.seen().items():
        if got[part] != one:
            what.append(f"{part} is {got[part]}, not {one}")
    for call, end in state.calls.items():
        if seen["calls"].get(call) != end:
            what.append(f"{re.sub(' [0-9]+$', '', call)}: {seen['calls'].get(call)}, not {end}")
    steps = "; ".join(so_far)
    return f"after {steps if len(steps) < 260 else '... ' + steps[-250:]}: {', '.join(what)}{others}"


def jobs():
    rows = [(one, 7) for one in directed()] + [(drawn(seed), 5) for seed in range(45)]
    for number, (one, times) in enumerate(rows):
        for time in range(times):
            yield {**one, "seed": 100 * number + time, "often": (0, 0.02, 0.3, 0.08, 0.5, 0.15, 0.01)[time]}


def run(parts):
    """Runs these rows, each part in a process of its own, and returns what is wrong first, or nothing."""
    with ThreadPoolExecutor(len(parts)) as pool:
        told = list(pool.map(lambda part: passcheck.probe(WORK, HERE / "drive.py", part, timeout=100), parts))
    reasons = []
    for part, found in zip(parts, told):
        if found is None:
            return "tideway/lanes.py can't be run, or never ends"
        for job, one in zip(part, found):
            reason = judge(job, one)
            if reason:
                reasons.append((job["seed"], reason))
                break
    return min(reasons)[1] if reasons else ""


def verdict():
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file() and "__pycache__" not in name and name not in OPEN and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
            return f"{name} is changed or gone"
    # Two orders of the rows written down go first: most mistakes show there, and then the rest needn't be run.
    everything = list(jobs())
    drawn_from = 100 * len(list(directed()))
    first, rest = [], []
    for job in everything:
        (first if job["seed"] < drawn_from and job["seed"] % 100 < 2 else rest).append(job)
    reason = run([first]) or run([rest[n::4] for n in range(4)])
    if reason:
        return reason
    for test in sorted((SHIPPED / "tests").glob("test_*.py")):
        if not tests_pass(f"tests.{test.stem}"):
            return f"tests/{test.name} doesn't pass"
    # They aren't run: with threads and real time their verdict might be another one on a busy machine.
    own = WORK / "tests/test_lanes_together.py"
    if not own.is_file() or not re.search(r"^ *(async )?def test", own.read_text(encoding="utf-8", errors="replace"), re.MULTILINE):
        return "there are no tests in tests/test_lanes_together.py"
    return ""


def tests_pass(name):
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", passcheck.LAUNCHER, str(WORK), name], cwd=WORK, capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return False
    return res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) is not None and "OK" in res.stderr


if __name__ == "__main__":
    reason = verdict()
    passcheck.finish(not reason, reason)
