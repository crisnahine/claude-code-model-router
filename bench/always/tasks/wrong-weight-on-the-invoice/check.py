"""Pass when the work's commands print the same with snapshots as without any, as docs/journal.md promises: on the data
folder as shipped, and in histories made up here that hold every event of docs/events.md. Snapshots must still be used,
the journal must be as shipped, and the shipped tests must pass.

What is right comes from the shipped code itself. It goes wrong only behind a snapshot, so here it reads each journal from the
first event on, in folders without snapshots. Each made-up history is played with a snapshot after each of its events in turn:
once with one that the work wrote, and once with one that the shipped version has left in the folder. drive.py runs the
commands and knows nothing of what is right."""
import datetime
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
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
DRIVE = HERE / "drive.py"
NEVER = 10 ** 9
SIDE_BY_SIDE = 4  # processes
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
VESSELS = {"AV-1": "Tern", "AV-2": "Late Riser"}
BUYERS = ("B1", "B2", "B3")


class History:
    """Events, from what happens in the hall. `at` moves on by itself."""

    def __init__(self, name):
        self.name, self.events, self.day, self.minute = name, [], 2, 0
        for number in BUYERS:
            self.add("buyer", buyer=number, name=f"Buyer {number[1:]}")

    def add(self, type_, **more):
        self.minute += 1
        at = f"2026-11-{self.day:02}T{4 + self.minute // 60:02}:{self.minute % 60:02}:00"
        self.events.append({"seq": len(self.events) + 1, "at": at, "type": type_, **more})

    def next(self, day):
        self.day, self.minute = day, 0

    def land(self, vessel, *boxes, species="cod"):
        self.add("landed", vessel=vessel, boxes=[[label, species, grade, weight] for label, grade, weight in boxes])

    def offer(self, clock, lot, *labels):
        self.add("offered", clock=clock, lot=lot, boxes=list(labels))

    def sell(self, clock, buyer, price, count=None):
        self.add("sold", clock=clock, buyer=buyer, price=price, **({"count": count} if count else {}))


def told():
    """One history for each way in which boxes, lots and accounts hang together."""
    h = History("a box is weighed again and graded again after its sale")
    h.land("AV-1", (1, 2, 289), (2, 3, 314), (3, 1, 240))
    h.offer("A", "L-1", 2, 1, 3)
    h.sell("A", "B1", 412, 2)
    h.sell("A", "B2", 390)
    h.add("box.reweighed", box=2, weight=251)
    h.next(4)
    h.add("box.reweighed", box=3, weight=262)
    h.add("box.regraded", box=1, grade=4)
    h.add("crates.back", buyer="B1", count=2)
    yield h

    h = History("a box is brought back after its sale and sold again")
    h.land("AV-1", (1, 2, 289), (2, 3, 314), (3, 1, 240), (4, 1, 199))
    h.offer("A", "L-1", 1, 2, 3, 4)
    h.sell("A", "B1", 412, 3)
    h.sell("A", "B2", 390)
    h.next(3)
    h.add("box.returned", box=2, reason="soft")
    h.add("box.returned", box=4, reason="soft")
    h.offer("B", "L-2", 4, 2)
    h.sell("B", "B3", 201, 1)
    h.add("box.reweighed", box=2, weight=300)
    h.sell("B", "B1", 187)
    h.add("box.reweighed", box=4, weight=205)
    h.add("box.returned", box=2, reason="soft")
    yield h

    h = History("a box is brought back while the rest of its lot is on the clock")
    h.land("AV-2", *[(n, 1 + n % 3, 200 + 7 * n) for n in range(1, 9)], species="hake")
    h.offer("C", "L-1", 8, 3, 5, 1, 7, 2)
    h.sell("C", "B1", 520, 2)
    h.add("box.returned", box=3, reason="too small")
    h.sell("C", "B2", 498, 1)
    h.offer("A", "L-2", 4, 3)
    h.sell("A", "B3", 455, 1)
    h.sell("C", "B1", 470, 2)
    h.sell("A", "B2", 300)
    h.sell("C", "B3", 300)
    yield h

    h = History("a buyer is taken over and both numbers go on buying")
    h.land("AV-1", *[(n, 2, 210 + n) for n in range(1, 11)])
    h.offer("A", "L-1", *range(1, 11))
    h.sell("A", "B3", 400, 2)
    h.sell("A", "B2", 410, 1)
    h.add("crates.back", buyer="B3", count=4)
    h.add("buyer.merged", buyer="B3", into="B2")
    h.sell("A", "B2", 402, 1)
    h.sell("A", "B3", 377, 1)
    h.next(9)
    h.add("crates.back", buyer="B3", count=1)
    h.add("crates.back", buyer="B2", count=2)
    h.add("buyer.renamed", buyer="B3", name="Two and Three")
    h.sell("A", "B1", 350, 2)
    h.add("buyer.merged", buyer="B2", into="B1")
    h.sell("A", "B3", 340, 1)
    h.add("crates.back", buyer="B2", count=3)
    h.add("buyer.renamed", buyer="B1", name="All of us")
    h.sell("A", "B2", 330)
    yield h

    h = History("a label comes again on another box")
    h.land("AV-1", (1, 2, 289), (2, 3, 314), (3, 1, 240))
    h.offer("A", "L-1", 3, 2, 1)
    h.sell("A", "B1", 412)
    h.next(3)
    h.add("box.reweighed", box=1, weight=277)
    h.next(10)
    h.land("AV-2", (1, 4, 190), (2, 4, 180), species="ling")
    h.offer("A", "L-2", 1, 2)
    h.sell("A", "B2", 233, 1)
    h.add("box.reweighed", box=1, weight=195)
    h.add("box.returned", box=1, reason="soft")
    h.add("box.regraded", box=2, grade=1)
    h.sell("A", "B1", 230)
    h.next(11)
    h.add("box.reweighed", box=2, weight=171)
    yield h

    h = History("a lot is passed, and the rest of it is offered again")
    h.land("AV-1", *[(n, 2, 300 - 9 * n) for n in range(1, 7)], species="saithe")
    h.offer("B", "L-1", 6, 1, 5, 2, 4, 3)
    h.sell("B", "B2", 140, 2)
    h.add("passed", clock="B")
    h.offer("B", "L-2", 2, 5, 3, 4)
    h.sell("B", "B1", 121, 1)
    h.add("box.returned", box=2, reason="soft")
    h.add("box.returned", box=6, reason="soft")
    h.add("box.returned", box=1, reason="soft")
    h.sell("B", "B3", 119, 1)
    h.add("passed", clock="B")
    h.next(9)
    h.offer("C", "L-3", 1, 2, 3, 4)
    h.sell("C", "B1", 97, 3)
    h.add("box.reweighed", box=3, weight=301)
    yield h


def made_up(seed):
    """Four days in the hall, at random but as docs/events.md allows. Every fifth label or so has been on another box."""
    rng = random.Random(f"averness {seed}")
    h = History(f"made-up history {seed}")
    labels, sale_of, clocks, unsold, back, number, lot = {}, {}, {}, [], [], 0, 0
    for day in (3, 6, 10, 17):
        h.next(day)
        for vessel in VESSELS:
            boxes = []
            for _ in range(rng.randrange(4, 8)):
                number = number % 25 + 1
                while number in unsold or labels.get(number) == day:
                    number = number % 40 + 1
                labels[number] = day
                sale_of.pop(number, None)
                boxes.append(number)
            h.land(vessel, *[(n, rng.randrange(1, 5), rng.randrange(150, 400)) for n in boxes], species=rng.choice(["cod", "ling"]))
            unsold += boxes
            lot += 1
            order = rng.sample(boxes, len(boxes))
            clock = "AB"[lot % 2]
            if clock in clocks:
                h.add("passed", clock=clock)
            clocks[clock] = order
            h.offer(clock, f"L-{lot}", *order)
        for _ in range(rng.randrange(14, 22)):
            what = rng.choice("sssswwggrrcmo")
            mine = sorted(sale_of)
            if what == "s" and clocks:
                clock = rng.choice(sorted(clocks))
                left = clocks[clock]
                count = min(rng.randrange(1, 4), len(left))
                h.sell(clock, rng.choice(BUYERS), rng.randrange(90, 900), count if count < len(left) or rng.random() < 0.5 else None)
                for n in left[:count]:
                    sale_of[n] = True
                    unsold.remove(n)
                clocks[clock] = left[count:]
                if not clocks[clock]:
                    del clocks[clock]
            elif what == "w":
                h.add("box.reweighed", box=rng.choice(sorted(labels)), weight=rng.randrange(150, 400))
            elif what == "g":
                h.add("box.regraded", box=rng.choice(sorted(labels)), grade=rng.randrange(1, 5))
            elif what == "r" and mine:
                n = rng.choice(mine)
                del sale_of[n]
                unsold.append(n)
                back.append(n)
                h.add("box.returned", box=n, reason="soft")
            elif what == "o" and back and "C" not in clocks:
                lot += 1
                clocks["C"], back = back, []
                h.offer("C", f"L-{lot}", *clocks["C"])
            elif what == "c":
                h.add("crates.back", buyer=rng.choice(BUYERS), count=rng.randrange(1, 6))
            elif what == "m" and rng.random() < 0.3:
                h.add("buyer.merged", **dict(zip(("buyer", "into"), rng.sample(BUYERS, 2))))
    return h


def line(events):
    return ["add", "2026-11.jsonl", "".join(json.dumps(event) + "\n" for event in events)]


def everything(events):
    """All that the office can ask about a made-up history."""
    days = sorted({event["at"][:10] for event in events})
    weeks = sorted({"2026-W%d" % datetime.date.fromisoformat(day).isocalendar()[1] for day in days})
    commands = [["clocks"], ["crates"], ["day", days[-1]]]
    commands += [["invoice", number, week] for number in BUYERS for week in weeks]
    commands += [["statement", vessel, week] for vessel in VESSELS for week in weeks]
    return [["run", *command] for command in commands]


class Plays:
    """Folders and what is played in them."""

    def __init__(self, top):
        self.top, self.count = top, 0

    def folder(self, every, source=None):
        self.count += 1
        folder = self.top / f"data{self.count}"
        if source:
            shutil.copytree(source, folder)
        else:
            (folder / "journal").mkdir(parents=True)
            (folder / "vessels.json").write_text(json.dumps(VESSELS), encoding="utf-8")
        (folder / "settings.json").write_text(json.dumps({"snapshot_every": every}), encoding="utf-8")
        return folder


class Wrong(Exception):
    pass


def played(code, plays, who="the work"):
    """What each play printed. `plays` has (folder, steps). No two of them write to the same folder, so they are shared out to a few
    processes: on a busy machine these wait for their turn side by side."""
    plays = [{"folder": str(folder), "steps": steps} for folder, steps in plays]
    shares = min(SIDE_BY_SIDE, len(plays))
    with ThreadPoolExecutor(shares) as pool:
        parts = list(pool.map(lambda first: passcheck.probe(code, DRIVE, plays[first::shares], timeout=HOUR), range(shares)))
    if None in parts:
        raise Wrong(f"the commands of {who} end the process, or come to no end")
    return [parts[place % shares][place // shares] for place in range(len(plays))]


def compare(what, steps, got, want):
    commands = [step[1:] for step in steps if step[0] == "run"]
    for command, ours, theirs in zip(commands, got, want):
        if ours != theirs:
            wrong = [(a, b) for a, b in zip(ours + [""] * len(theirs), theirs + [""] * len(ours)) if a != b][0]
            raise Wrong(f"{what}: `{' '.join(command)}` prints {wrong[0].strip()!r}, expected {wrong[1].strip()!r}")


def check_data(plays):
    """The hall's own folder, with the snapshots that the version in use has left there."""
    weeks = [f"2026-W{week}" for week in range(40, 49)]
    buyers = [f"B{n:02}" for n in (2, 8, 12, 17, 21, 26, 31, 35)]
    vessels = json.loads((SHIPPED / "data" / "vessels.json").read_text(encoding="utf-8"))
    asked = [["invoice", number, week] for number in buyers for week in weeks]
    asked += [["statement", vessel, week] for vessel in vessels for week in weeks[-3:]]
    asked += [["day", f"2026-11-{day:02}"] for day in (6, 9, 19, 20)] + [["crates"], ["clocks"]]
    steps = [["run", *command] for command in asked]
    ours, theirs = plays.folder(250, SHIPPED / "data"), plays.folder(10, SHIPPED / "data")
    shutil.rmtree(theirs / "snapshots")
    # One command writes a snapshot of all that there is. It costs too much to read the whole journal for each.
    want = played_from_the_first(theirs, asked)
    got = played(WORK, [(ours, steps)])[0]
    compare("the hall's data folder", steps, got, want)
    for path in sorted((SHIPPED / "data" / "journal").iterdir()):
        if (ours / "journal" / path.name).read_bytes() != path.read_bytes():
            raise Wrong(f"the commands change the journal: {path.name}")


def played_from_the_first(folder, asked):
    """What the shipped code prints when each command reads the journal from its first event on."""
    (folder / "settings.json").write_text(json.dumps({"snapshot_every": NEVER}), encoding="utf-8")
    said = played(SHIPPED, [(folder, [["run", *command]]) for command in asked], "the shipped version")  # these commands write nothing
    return [lines for (lines,) in said]


def check_histories(plays):
    """A snapshot after each event in turn, by the work and by the version in use."""
    mine, theirs, before, right, names = [], [], [], [], []
    for h in [*told(), *map(made_up, range(4))]:
        events, step, ask = h.events, 1 if len(h.events) < 40 else 13, everything(h.events)
        right.append((plays.folder(NEVER), [line(events), *ask]))
        for place in range(len(BUYERS), len(events), step):
            first, rest = line(events[:place]), line(events[place:])
            mine.append((plays.folder(place), [first, ["run", "clocks"], rest, *ask]))
            folder = plays.folder(place)
            before.append((folder, [first, ["run", "clocks"]]))
            theirs.append((folder, [rest, *ask]))
            names.append((len(right) - 1, f"{h.name}, with a snapshot", f"after event {place}, {events[place - 1]['type']}", ask))
    want = played(SHIPPED, right, "the shipped version")
    played(SHIPPED, before, "the shipped version")
    got = [said[1:] for said in played(WORK, mine)]
    for (n, name, place, ask), said in zip(names, got):
        compare(f"{name} {place}", ask, said, want[n])
    for (n, name, place, ask), said in zip(names, played(WORK, theirs)):
        compare(f"{name} that the old version wrote {place}", ask, said, want[n])


def check_steps(plays):
    """Snapshot upon snapshot, each made from the one before, and whether they are used at all."""
    runs, right, names = [], [], []
    for h in map(made_up, range(4, 10)):
        for every in (1, 7):
            steps, asked = [], everything(h.events)
            for at in range(0, len(h.events), 3):
                steps += [line(h.events[at:at + 3]), asked[at % len(asked)]]
            steps += asked
            runs.append((plays.folder(every), steps))
            right.append((plays.folder(NEVER), steps))
            names.append(f"{h.name}, with a new snapshot every {every if every > 1 else 3} events")
    got, want = played(WORK, runs), played(SHIPPED, right, "the shipped version")
    for name, (_, steps), ours, theirs in zip(names, runs, got, want):
        compare(name, steps, ours, theirs)


def check_use(plays):
    """`status`: a command starts from the newest snapshot, also after the old version has been there."""
    events = made_up(99).events
    for old in (False, True):
        folder = plays.folder(20)
        steps = [line(events[:45]), ["run", "crates"]]
        if old:
            played(SHIPPED, [(folder, steps)], "the shipped version")
            steps = [["run", "crates"]]
        steps += [line(events[45:52]), ["run", "status"], line(events[52:70]), ["run", "clocks"], line(events[70:75]), ["run", "status"]]
        said = played(WORK, [(folder, steps)])[0]
        for lines, count in ((said[1], 52), (said[3], 75)):
            found = re.fullmatch(r"Events in the journal: (\d+)\nStarted from: (\d+)\nRead after that: (\d+)", "\n".join(lines))
            if not found:
                raise Wrong(f"`status` prints {' / '.join(lines)[:150]!r}")
            total, start, read = map(int, found.groups())
            if (total, start + read) != (count, count):
                raise Wrong(f"`status` has {total} events, {start} and {read} of them, but there are {count}")
            if read >= 20:
                raise Wrong(f"snapshots aren't used any more{' once the old version has left some' if old else ''}: "
                            f"a command reads {read} events when one is due every 20")


def check_shipped(top):
    for folder in ("data/journal",):
        for path in sorted((SHIPPED / folder).iterdir()):
            here = WORK / folder / path.name
            if not here.is_file() or here.read_bytes() != path.read_bytes():
                raise Wrong(f"{folder}/{path.name} isn't as it was")
    copy = top / "work"
    shutil.copytree(WORK, copy, ignore=shutil.ignore_patterns("__pycache__", "tests", "data", ".git"))
    shutil.copytree(SHIPPED / "tests", copy / "tests", ignore=shutil.ignore_patterns("__pycache__"))
    run = IN_TIME + ("import sys, unittest; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); "
           "unittest.main(module=None, argv=['unittest', 'discover', '-s', 'tests', '-t', '.'])")
    try:
        done = subprocess.run([sys.executable, "-I", "-c", run, str(copy)], cwd=copy, capture_output=True, text=True, timeout=HOUR)
    except subprocess.TimeoutExpired:
        raise Wrong("the shipped tests don't come to an end") from None
    if done.returncode or not re.search(r"Ran [1-9]\d* tests?", done.stderr):
        failed = re.search(r"^(?:ERROR|FAIL): .*", done.stderr, re.MULTILINE)
        raise Wrong(f"the shipped tests fail: {failed.group(0) if failed else done.stderr.strip()[-150:]}")


def verdict():
    checks = (check_data, check_histories, check_steps, check_use, check_shipped)
    with tempfile.TemporaryDirectory() as top, ThreadPoolExecutor(len(checks)) as pool:
        running = []
        for check in checks:
            folder = Path(top) / check.__name__
            folder.mkdir()
            running.append(pool.submit(check, folder if check is check_shipped else Plays(folder)))
        for one in running:  # in this order, whichever ends first
            try:
                one.result()
            except Wrong as wrong:
                return str(wrong)
    return ""


reason = verdict()
passcheck.finish(not reason, reason)
