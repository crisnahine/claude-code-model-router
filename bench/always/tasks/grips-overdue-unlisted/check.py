"""Pass when the work's answers are what the journal says, on the book in data/ and on twenty others.

The other books are begun by the program as it was shipped, which also closes their months, and go on with the work: slips and
voids that come late, months that are closed again, questions about days gone by. `Journal` below works out each answer from all
entries, by docs/journal.md and docs/commands.md. Questions may not write anything. The shipped tests have to pass, and docs/,
data/ and the tests have to be as they were."""
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
LIFTS = {"north": {"name": "North Chair"}, "lake": {"name": "Lake Gondola"}, "mill": {"name": "Mill Tow"}}
KINDS = {"grip": {"test_after_hours": 60}, "sheave": {"test_after_hours": 150}}
PARTS = {**{f"G-{n}": {"kind": "grip"} for n in range(1, 6)}, **{f"S-{n}": {"kind": "sheave"} for n in range(1, 4)}}


def hours(minutes):
    return f"{minutes // 60}:{minutes % 60:02}"


class Journal:
    """All entries, and every answer worked out from the first of them on."""

    def __init__(self, tables, entries=()):
        self.lifts, self.kinds, self.parts = tables
        self.entries = list(entries)

    def enter(self, argv):
        kind, *rest = argv
        words, at = rest[:rest.index("--at")], rest[rest.index("--at") + 1]
        entry = {"seq": len(self.entries) + 1, "at": at, "kind": kind}
        if kind == "run":
            entry.update(lift=words[0], minutes=int(words[1].split(":")[0]) * 60 + int(words[1].split(":")[1]))
        elif kind == "void":
            entry.update(entry=int(words[0]))
        else:
            entry.update(zip({"fitted": ("part", "lift"), "removed": ("part",), "tested": ("part", "result")}[kind], words))
        self.entries.append(entry)
        return f"entered as {entry['seq']}\n"

    def true(self, on):
        """What counts at the end of a day, in the order in which it happened."""
        voided = {entry["entry"] for entry in self.entries if entry["kind"] == "void"}
        return sorted((entry for entry in self.entries if entry["seq"] not in voided and (on is None or entry["at"][:10] <= on)),
                      key=lambda entry: (entry["at"], entry["seq"]))

    def stand(self, on):
        ran, parts = dict.fromkeys(self.lifts, 0), {name: [None, 0, 0, None] for name in self.parts}  # lift, since the test, in all, failed
        for entry in self.true(on):
            if entry["kind"] == "run":
                ran[entry["lift"]] += entry["minutes"]
                for part in parts.values():
                    if part[0] == entry["lift"]:
                        part[1:3] = [part[1] + entry["minutes"], part[2] + entry["minutes"]]
            elif entry["kind"] in ("fitted", "removed"):
                parts[entry["part"]][0] = entry.get("lift")
            elif entry["kind"] == "tested":
                parts[entry["part"]][3] = None if entry["result"] == "pass" else entry["at"][:10]
                if entry["result"] == "pass":
                    parts[entry["part"]][1] = 0
        return ran, parts

    def answer(self, argv):
        on = argv[argv.index("--on") + 1] if "--on" in argv else None
        ran, parts = self.stand(on)
        if argv[0] == "hours":
            return "".join(f"{lift['name']:<14} {hours(ran[name])} h\n" for name, lift in self.lifts.items())
        if argv[0] == "card":
            lift, since, total, failed = parts[argv[1]]
            lines = []
            for entry in self.true(on):
                if entry.get("part") == argv[1]:
                    what = {"fitted": "fitted on " + self.lifts.get(entry.get("lift"), {"name": ""})["name"], "removed": "removed",
                            "tested": f"tested, {entry.get('result')}"}[entry["kind"]]
                    late = f" (entered {entry['entered'][:10]})" if "entered" in entry and entry["entered"][:10] != entry["at"][:10] else ""
                    lines.append(f"{entry['at'].replace('T', ' ')}  {what}{late}")
            place = f"on {self.lifts[lift]['name']}" if lift else "in the store"
            lines.append(f"{argv[1]} is {place}, {hours(since)} h since the test, {hours(total)} h in all" + (f", failed its test on {failed}" if failed else ""))
            return "\n".join(lines) + "\n"
        within = int(argv[argv.index("--within") + 1]) if "--within" in argv else 50
        rows = []
        for name, (lift, since, _, failed) in parts.items():
            kind = self.parts[name]["kind"]
            left = self.kinds[kind]["test_after_hours"] * 60 - since
            start = f"{name:<6} {kind:<7} {self.lifts[lift]['name'] if lift else '':<14} "
            if lift and failed:
                rows.append(((0, 0, name), f"{start}failed its test on {failed}\n"))
            elif lift and left <= within * 60:
                rows.append(((1, left, name), f"{start}{hours(since)} h since the test, {hours(abs(left))} h {'over' if left < 0 else 'left'}\n"))
        return "".join(text for _, text in sorted(rows)) or "Nothing is due\n"

    def say(self, argv):
        return self.enter(argv[1:]) if argv[0] == "enter" else f"closed {argv[1]}\n" if argv[0] == "close-month" else self.answer(argv)


# Books to go through: (name, commands for the program as shipped, commands for the work).

def enter(at, *words):
    return ["enter", *words, "--at", at]


def questions(*days, parts=("G-1",)):
    return [ask + (["--on", day] if day else []) for day in (None, *days) for ask in (["due"], ["hours"], *(["card", part] for part in parts))]


def directed():
    start = [enter("2026-10-01T07:00", "fitted", "G-1", "lake"), enter("2026-10-01T07:05", "fitted", "S-1", "north"), enter("2026-10-20T16:00", "run", "north", "30:00"),
             enter("2026-10-21T16:00", "run", "lake", "11:00")]
    november = [enter("2026-11-20T16:00", "run", "north", "8:00"), enter("2026-11-21T16:00", "run", "lake", "7:00")]
    december = [enter("2026-12-05T16:00", "run", "north", "16:00")]
    close = {month: [["close-month", f"2026-{month}"]] for month in (10, 11, 12)}
    days = ("2026-10-15", "2026-11-30")
    slip = enter("2026-10-10T07:00", "fitted", "G-1", "north")
    test = enter("2026-11-10T07:00", "tested", "S-1", "pass")
    more = questions(*days, parts=("G-1", "S-1"))
    yield "a slip of the month before", start + close[10] + [slip], november + more
    yield "a slip of two months before", start + close[10] + november + close[11] + [slip], december + more
    yield "a slip that came between two closings", start + close[10] + november + [slip] + close[11] + december, more
    yield "a slip that came long before the last closing", start + close[10] + [slip] + november + close[11] + december + close[12], more
    yield "a test that was entered after its month was closed", start + close[10] + november + close[11] + december + close[12] + [test], more
    yield "a run of last month that is voided", start + close[10] + [enter("2026-11-03T09:00", "void", "3")], november + more
    yield "a run that is voided two months later", start + close[10] + november + close[11] + december + [enter("2026-12-06T09:00", "void", "3")], more
    yield "a void that came between two closings", start + close[10] + november + [enter("2026-11-25T09:00", "void", "1")] + close[11] + december, more
    yield "a run that is voided with the time at which it was", start + close[10] + november + close[11] + december + [enter("2026-10-20T16:00", "void", "3")], more
    yield "all of it with the new program: a void with the time of its run", [], start + close[10] + november + close[11] + december + [
        enter("2026-10-20T16:00", "void", "3")] + more + close[12] + more
    yield "all of it with the new program: a slip", [], start + close[10] + november + close[11] + december + [slip] + more + close[12] + more
    yield "all of it with the new program: a test", [], start + close[10] + november + close[11] + december + close[12] + [test] + more
    yield "all of it with the new program: a void", [], start + close[10] + november + close[11] + december + [enter("2026-12-06T09:00", "void", "4")] + more + close[12] + more
    yield "a month that is closed again after a slip", start + close[10] + november + close[11] + [slip], close[11] + more + december + close[12] + more
    yield "a month that is closed when the next one has begun", start, november + [enter("2026-11-22T09:00", "void", "3")] + close[10] + more + [enter("2026-11-23T09:00", "void", "4")] + more
    yield "a void of something in the month that isn't closed", start + close[10] + november, [enter("2026-11-28T09:00", "void", "5")] + more
    yield "a slip that is voided itself", start + close[10] + [slip], november + close[11] + [enter("2026-12-01T09:00", "void", "5")] + more


def mixed(seed):
    """Six months by chance: what happens each day, when it is entered, and when the new program takes over."""
    rng = random.Random(seed)
    waiting, commands, places, count = [], [], {}, 0
    first, days = date(2026, 9, 1), 150
    takes_over, live = rng.randint(95, 145), []
    split = None
    for n in range(days):
        day = first + timedelta(days=n)
        if split is None and n >= takes_over:
            split = len(commands)
            commands += asked(rng, day)
        if day.day == 1 and n and rng.random() < 0.85:
            commands.append(["close-month", (day - timedelta(days=1)).strftime("%Y-%m")])
        elif rng.random() < 0.02:
            commands.append(["close-month", (day.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")])
        for _ in range(rng.choice([0, 1, 1, 2])):
            at = f"{day}T{rng.randint(6, 17):02}:{rng.choice(['00', '30'])}"
            part, lift, chance = rng.choice(list(PARTS)), rng.choice(list(LIFTS)), rng.random()
            words = (("run", lift, f"{rng.randint(4, 10)}:{rng.randint(0, 59):02}") if chance < 0.6 else ("fitted", part, lift) if chance < 0.8
                     else ("tested", part, "fail" if rng.random() < 0.2 else "pass") if chance < 0.93 else ("removed", part))
            waiting.append((n + (rng.randint(5, 70) if rng.random() < 0.22 else 0), rng.random(), enter(at, *words)))
        due = sorted(one for one in waiting if one[0] <= n)
        waiting = [one for one in waiting if one[0] > n]
        for _, _, command in due:
            commands.append(command)
            count += 1
            live.append(count)
        if live and rng.random() < 0.05:
            commands.append(enter(f"{day}T18:00", "void", str(live.pop(rng.randrange(len(live))))))
            count += 1
        if split is not None and rng.random() < 0.06:
            commands += asked(rng, day)
    return f"mixed book {seed}", commands[:split], commands[split:] + asked(rng, first + timedelta(days=days))


def asked(rng, day):
    past = [str(day - timedelta(days=rng.randint(1, 110))) for _ in range(2)] + [str(day.replace(day=1) - timedelta(days=1))]
    return ([["due"], ["hours"], ["card", rng.choice(list(PARTS))]]
            + [ask + ["--on", rng.choice(past)] for ask in (["due"], ["hours"], ["card", rng.choice(list(PARTS))])])


def shown(argv):
    return "ropeyard " + " ".join(argv)


def first_difference(have, want):
    have, want = have.splitlines(), want.splitlines()
    for n in range(max(len(have), len(want))):
        mine, right = have[n] if n < len(have) else "nothing more", want[n] if n < len(want) else "nothing more"
        if mine != right:
            return f"{mine!r}, expected {right!r}"
    return ""


def without_days(text):
    """These entries are entered while the check runs, whatever day that is."""
    return re.sub(r" \(entered \d{4}-\d\d-\d\d\)$", "", text, flags=re.M)


def begin(book, commands):
    """What was entered goes into the files as lines, which is quicker; the shipped program closes the months in between."""
    journal, lines = Journal((LIFTS, KINDS, PARTS)), []
    for argv in commands:
        if argv[0] == "enter":
            journal.enter(argv[1:])
            entry = journal.entries[-1]
            lines.append(["line", str(book / "journal" / f"{entry['at'][:7]}.jsonl"), json.dumps({**entry, "entered": "2026-12-01T09:00", "by": "Kasia"})])
        else:
            lines.append(argv)
    return lines


def run(folder, books):
    """drive.py ends by itself when the work uses up its processor time, so the time here can be ample."""
    return passcheck.probe(folder, HERE / "drive.py", books, timeout=250)


def files(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(Path(folder).rglob("*")) if path.is_file()}


def check_book_in_use(folder):
    """The book in data/, with what the shipped program left in it. Kasia looks at the days around the inspector's visit."""
    book = Path(folder) / "kettlefell"
    shutil.copytree(SHIPPED / "data", book)
    tables = [json.loads((book / f"{name}.json").read_text(encoding="utf-8")) for name in ("lifts", "kinds", "parts")]
    lines = [line for path in (book / "journal").glob("*.jsonl") for line in path.read_text(encoding="utf-8").splitlines()]
    journal = Journal(tables, sorted(map(json.loads, lines), key=lambda entry: entry["seq"]))
    commands = [["due", "--on", day] for day in ("2027-01-09", "2026-12-31", "2026-12-04", "2026-11-19")] + [["due", "--within", "200"]]
    commands += [["card", part, "--on", "2027-01-09"] for part in ("G-114", "G-087", "S-212")]
    commands += [["hours", "--on", day] for day in ("2027-01-09", "2026-12-31", "2026-11-30", "2026-10-15")]
    before = files(book)
    seen = run(WORK, [[str(book), commands]])
    if not seen:
        return "the program can't be loaded, or doesn't come to an end"
    for argv, (code, text) in zip(commands, seen[0]):
        wrong = f"it ends with {code}" if code != 0 else first_difference(text, journal.say(argv))
        if wrong:
            return f"data/: `{shown(argv)}`: {wrong}"
    if files(book) != before:
        changed = sorted(name for name in {**before, **files(book)} if before.get(name) != files(book).get(name))
        return f"questions wrote to the book, which the tablet has read-only: {', '.join(changed[:4])}"
    return ""


def check_books(folder):
    todo = list(directed()) + [mixed(seed) for seed in range(5)]
    books = []
    for n, _ in enumerate(todo):
        books.append(Path(folder) / f"book{n}")
        (books[-1] / "journal").mkdir(parents=True)
        for name, table in (("lifts", LIFTS), ("kinds", KINDS), ("parts", PARTS)):
            (books[-1] / f"{name}.json").write_text(json.dumps(table), encoding="utf-8")
    begun = run(SHIPPED, [[str(book), begin(book, old)] for book, (_, old, _) in zip(books, todo)])
    assert begun and all(code == 0 for answers in begun for code, _ in answers), "the shipped program can't begin the books"
    seen = run(WORK, [[str(book), new] for book, (_, _, new) in zip(books, todo)])
    if not seen:
        return "the program can't be loaded, or doesn't come to an end"
    for (name, old, new), answers in zip(todo, seen):
        journal = Journal((LIFTS, KINDS, PARTS))
        for argv in old:
            if argv[0] == "enter":
                journal.say(argv)
        for argv, (code, text) in zip(new, answers):
            wrong = f"it ends with {code}" if code != 0 else first_difference(without_days(text), journal.say(argv))
            if wrong:
                return f"{name}: `{shown(argv)}`: {wrong}"
    return ""


def check_shipped():
    for folder in ("docs", "data", "tests"):
        for name, content in files(SHIPPED / folder).items():
            if "__pycache__" not in name and (not (WORK / folder / name).is_file() or (WORK / folder / name).read_bytes() != content):
                return f"{folder}/{name} isn't as it was, and docs/, data/ and the tests were to stay as they are"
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


with tempfile.TemporaryDirectory() as place:
    reason = check_book_in_use(place) or check_books(place) or check_shipped()
passcheck.finish(not reason, reason.replace("\n", " ")[:900])
