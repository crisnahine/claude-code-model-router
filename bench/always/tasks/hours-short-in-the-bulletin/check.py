"""Pass when every command of swellbook prints what docs/ says, on stores that the shipped version filled, on new ones and on
those that began with the one and go on with the other; when each new segment is what docs/store.md says; and when commands
that only look change nothing. docs/, data/ and the tests have to be as they were shipped, and those tests have to pass.

drive.py runs the commands, first with the shipped version, to make the old stores, and then with the work. Model below works out
what is right from the lines of the passes alone. It never reaches the work's process."""
import importlib.util
import json
import random
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
HOUR, DAY = 3600, 86400


def at(text):
    return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def show(time):
    return datetime.fromtimestamp(time, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def tenth(value):
    return f"{value // 10}.{value % 10}"


# What is right.

class Model:
    def __init__(self):
        self.next, self.ahead, self.held = 1, {}, {}  # held: (buoy, time) -> (n, wave, gust, pressure)

    def take(self, text):
        count = 0
        for line in text.splitlines():
            words = line.split()
            if words[0] in ("#", "received"):
                continue
            if words[0] == "clock":
                self.ahead[words[1], words[2]] = int(words[3])
                continue
            buoy, setting, clock, *values = words
            self.held[buoy, at(clock) - self.ahead[buoy, setting]] = (self.next, *(int(value.replace(".", "")) for value in values))
            self.next, count = self.next + 1, count + 1
        return count

    def buoys(self):
        return sorted({buoy for buoy, _ in self.held})

    def between(self, buoy, start, end):
        return [(time, *values[1:]) for (one, time), values in sorted(self.held.items()) if one == buoy and start <= time < end]

    def lines(self, argv):
        what, *rest = argv
        if what == "bulletin":
            start = at(rest[0] + "T00:00:00Z")
            yield "buoy hour   n  wave   gust pressure"
            for buoy in self.buoys():
                for hour in range(24):
                    found = self.between(buoy, start + hour * HOUR, start + (hour + 1) * HOUR)
                    values = "-", "-", "-"
                    if found:
                        waves = [wave for _, wave, _, _ in found]
                        values = tenth((2 * sum(waves) + len(waves)) // (2 * len(waves))), tenth(max(row[2] for row in found)), tenth(min(row[3] for row in found))
                    yield "{:<4} {:02}   {:>3} {:>5} {:>6} {:>8}".format(buoy, hour, len(found), *values)
        elif what == "readings":
            for time, *values in self.between(rest[0], at(rest[1]), at(rest[2])):
                yield " ".join([show(time), *map(tenth, values)])
        elif what == "latest":
            for buoy in self.buoys():
                time, *values = self.between(buoy, 0, 1 << 40)[-1]
                old = self.between(buoy, time - 3 * HOUR, time - 2 * HOUR)
                change = "-" if not old else "{:+d}".format(values[2] - old[0][3])
                yield f"{buoy:<4} {show(time)} {' '.join(map(tenth, values))} {change if not old else change[0] + tenth(int(change[1:]))}"
        elif what == "gaps":
            start = at(rest[1] + "T00:00:00Z")
            found = [row[0] for row in self.between(rest[0], start, start + DAY)]
            for one, other in zip(found, found[1:]):
                if other - one > 900:
                    yield f"{show(one)} to {show(other)}, {(other - one) // 60} min"


# What a store holds, by docs/store.md.

def rows_of(text):
    for line in text.splitlines()[1:]:
        buoy, time, n, wave, gust, pressure = line.split()
        yield (buoy, int(time)), (int(n), int(wave), int(gust), int(pressure))


def held_in(files):
    """The reading that counts for each buoy and time in the files of a store."""
    found, ahead = {}, json.loads(files.get("clocks.json", "{}"))
    rows = [row for name, text in files.items() if name.endswith(".seg") for row in rows_of(text)]
    for line in files.get("log.txt", "").splitlines():
        n, buoy, setting, clock, *values = line.split()
        rows.append(((buoy, int(clock) - ahead[buoy][setting]), (int(n), *map(int, values))))
    for key, row in rows:
        if key not in found or found[key][0] < row[0]:
            found[key] = row
    return found


def wrong_segment(text):
    """What docs/store.md says otherwise about a segment, or nothing."""
    try:
        header = json.loads(text.splitlines()[0])
        rows = [key for key, _ in rows_of(text)]
        named = [header[name] for name in ("format", "rows", "first", "last", "index")]
        places = [(buoy, time, place) for buoy, time, place in named[4]]
    except (ValueError, KeyError, IndexError, TypeError):
        return "can't be read by docs/store.md"
    for one, other in zip(rows, rows[1:]):
        if one == other:
            return f"has {one[0]} at {show(one[1])} twice"
        if one > other:
            return f"isn't in the order of buoy and time: {one[0]} at {show(one[1])} comes before {other[0]} at {show(other[1])}"
    lines, place, index = text.splitlines(keepends=True)[1:], 0, []
    for number, line in enumerate(lines):
        if number % 32 == 0:
            index.append((*rows[number], place))
        place += len(line.encode())
    if named[0] != 1:
        return f"has the format {named[0]}, not 1"
    if named[1] != len(rows) or tuple(named[2]) != rows[0] or tuple(named[3]) != rows[-1]:
        return "has a wrong `rows`, `first` or `last` in its header"
    return "has a wrong index" if places != index else ""


# Passes to try.

def reading(buoy, setting, clock, values):
    return f"{buoy} {setting} {show(clock)} {' '.join(map(tenth, values))}"


class Sea:
    """Some buoys whose clocks are set now and then, and the passes that hear them."""

    def __init__(self, seed, buoys=3, days=4, set_back=(1200, 9000), every=600):
        self.rng = rng = random.Random(seed)
        self.start = at("2026-10-05T00:00:00Z") + 86400 * rng.randrange(20)
        self.end = self.start + days * DAY
        self.clocks, self.readings = [], []  # (buoy, setting, ahead), and (time in UTC, buoy, setting, clock, values)
        self.settings = {}
        for buoy in rng.sample(["GR2", "KB4", "OL9", "SR2", "TN1", "WH7", "KB41", "A1"], buoys):
            setting, begin, moments = rng.randint(1, 12), self.start, []
            while begin < self.end:
                stop = begin + rng.randint(9, 60) * HOUR + rng.randrange(HOUR)
                ahead = rng.choice((rng.randint(-90, 90), rng.randint(*set_back), rng.randint(*set_back), -rng.randint(*set_back)))
                self.clocks.append((buoy, setting, ahead))
                moments.append((begin, setting, ahead))
                clock = -(-(begin + ahead) // every) * every
                while clock - ahead < min(stop, self.end):
                    if rng.random() > 0.03:
                        self.readings.append((clock - ahead, buoy, setting, clock, self.values()))
                    clock += every
                begin, setting = stop, setting + 1
            self.settings[buoy] = moments

    def values(self):
        return self.rng.randint(1, 120), self.rng.randint(0, 420), self.rng.randint(9500, 10400)

    def passes(self):
        """The texts of the passes, in the order in which they're taken in: most in the order of time, some late."""
        moment, found, rng = self.start + 3 * HOUR, [], self.rng
        while moment < self.end + 5 * HOUR:
            back, lines = rng.choice((5, 7, 9)) * HOUR, ["# NOR-2, dish 1", f"received {show(moment)}"]
            due = [one for one in self.readings if moment - back <= one[0] < moment]
            for buoy in sorted({one[1] for one in due}):
                mine = [one for one in due if one[1] == buoy]
                numbers = sorted({one[2] for one in mine})
                lines += [f"clock {buoy} {number} {ahead}" for name, number, ahead in self.clocks if name == buoy and number in numbers]
                for _, _, setting, clock, values in mine:
                    lines.append(reading(buoy, setting, clock, self.values() if rng.random() < 0.1 else values))
            found.append("\n".join(lines) + "\n")
            moment += rng.randint(100, 330) * 60
        for n in range(1, len(found) - 1):
            if rng.random() < 0.15:
                found[n], found[n + 1] = found[n + 1], found[n]
        return found

    def looks(self, count):
        """Commands that look at the hours around which a clock was set, and at others."""
        rng, found = self.rng, [["latest"]]
        for _ in range(count):
            buoy = rng.choice(sorted(self.settings))
            moment = rng.choice(self.settings[buoy])[0] + rng.randint(-9000, 9000)
            day = show(moment)[:10]
            found.append(rng.choice((["bulletin", day], ["gaps", buoy, day], ["readings", buoy, show(moment), show(moment + rng.randint(1, 5) * 1800)],
                                     ["readings", buoy, show(moment - rng.randint(1, 40) * HOUR), show(moment)])))
        return found


def one_pass(*lines):
    return "\n".join(lines) + "\n"


def run(buoy, setting, start, count, every=600, wave=20, gust=100):
    return [reading(buoy, setting, at(start) + n * every, (wave + n % 7, gust + n % 90, 10000 + n % 50)) for n in range(count)]


def everything(buoys, *days):
    return [["latest"], *(["bulletin", day] for day in days), *(["gaps", buoy, day] for buoy in buoys for day in days),
            *(["readings", buoy, f"{days[0]}T00:00:00Z", f"{days[-1]}T23:59:59Z"] for buoy in buoys)]


def shuffled_day(hour):
    """A buoy whose clock was 50 minutes ahead and was set right at `hour`, and one with a good clock."""
    return one_pass("clock KB4 1 3000", "clock KB4 2 0", "clock TN1 5 0", *run("KB4", 1, "2026-10-12T00:50:00Z", hour * 6),
                    *run("KB4", 2, f"2026-10-12T{hour:02}:05:00Z", 125 - hour * 6, wave=50), *run("TN1", 5, "2026-10-12T00:00:00Z", 90))


def shuffled_ends():
    """Two buoys whose clocks were 50 minutes ahead and were set right near midnight, where a segment begins and where it ends."""
    return one_pass("clock KB4 1 3000", "clock KB4 2 0", "clock TN1 5 3000", "clock TN1 6 0", *run("KB4", 1, "2026-10-12T00:30:00Z", 2),
                    *run("KB4", 2, "2026-10-12T00:05:00Z", 100, wave=50), *run("TN1", 5, "2026-10-12T00:40:00Z", 144), *run("TN1", 6, "2026-10-12T23:55:00Z", 3, wave=50))


def wrong_by_days():
    """A buoy whose clock was six days ahead, was set right after ten hours and began at 1970 four days later."""
    ahead = at("1970-01-01T00:00:00Z") - at("2026-10-16T15:00:00Z")
    return one_pass("clock KB4 1 518400", "clock KB4 2 0", f"clock KB4 3 {ahead}", *run("KB4", 1, "2026-10-18T00:00:00Z", 20, every=1800),
                    *run("KB4", 2, "2026-10-12T10:05:00Z", 200, every=1800, wave=50), *run("KB4", 3, "1970-01-01T00:00:00Z", 30, wave=30))


def jobs():
    """(name, steps with the shipped version, steps with the work, whether nothing can be written). A step is the text of a pass,
    or a command."""
    days = ["2026-11-26", "2026-11-27", "2026-11-28"]
    texts = [path.read_text() for path in sorted((SHIPPED / "data" / "passes").iterdir())]
    yield "the store in data/", texts, [["bulletin", day] for day in reversed(days)] + everything(("KB4", "SR2", "WH7"), *days), True
    yield "a new store with the passes in data/", [], texts + everything(("KB4", "SR2", "WH7"), *days) + [["tidy"]] + everything(("KB4",), *days), False
    looks = everything(("KB4", "TN1"), "2026-10-12") + [["readings", "KB4", f"2026-10-12T{hour:02}:{minute}:00Z", f"2026-10-12T{hour + 1:02}:{minute}:00Z"]
                                                         for hour in range(8, 21) for minute in ("00", "20")]
    for hour in (3, 10, 19, 20):
        yield f"a clock that was set back at {hour}:05, new", [], [shuffled_day(hour), *looks], False
        yield f"a clock that was set back at {hour}:05, old", [shuffled_day(hour)], looks, hour == 10
        yield f"a clock that was set back at {hour}:05, old, and tidied by the new version", [shuffled_day(hour), shuffled_day(hour + 1).replace(" 5.", " 6.")], \
            [["tidy"], *looks], False
    looks = everything(("KB4", "TN1"), "2026-10-11", "2026-10-12", "2026-10-13")
    yield "clocks that were set back where a segment begins and ends, new", [], [shuffled_ends(), *looks], False
    yield "clocks that were set back where a segment begins and ends, old", [shuffled_ends()], looks, False
    looks = everything(("KB4",), "2026-10-12", "2026-10-13", "2026-10-16", "2026-10-17") + [["readings", "KB4", "2026-10-12T08:00:00Z", "2026-10-12T12:00:00Z"]]
    yield "a clock that was wrong by days, new", [], [wrong_by_days(), *looks], False
    yield "a clock that was wrong by days, old", [wrong_by_days()], [*looks, wrong_by_days().replace(" 5.", " 6."), *looks, ["tidy"], *looks], False
    first = ["clock GR2 1 1200", "clock GR2 2 0", *run("GR2", 1, "2026-10-12T00:20:00Z", 100, wave=10)]
    second = run("GR2", 2, "2026-10-12T08:00:00Z", 110, wave=60, gust=200)
    for name, text in (("the later setting came last", one_pass(*first, *second)), ("the earlier setting came last", one_pass(*first[:2], *second, *first[2:]))):
        for old in (True, False):
            yield f"two settings for one time, {name}, {'old' if old else 'new'}", [text] * old, [text] * (not old) + everything(("GR2",), "2026-10-12"), False
        yield f"two settings for one time, {name}, in the log", [], [one_pass(*text.split("\n")[:2], *text.split("\n")[70:140])] + everything(("GR2",), "2026-10-12"), False
    for seed in range(14):
        sea = Sea(100 + seed, buoys=1 + seed % 4, days=3 + seed % 3)
        passes = sea.passes()
        cut = 0 if seed % 3 == 0 else len(passes) * (2 + seed % 3) // 5
        old = passes[:cut]
        if seed % 2 and cut > 6:
            old.insert(cut * 2 // 3, ["tidy"])
        new = [step for n, text in enumerate(passes[cut:]) for step in ([text, *sea.looks(1)] if n % 3 else [text])]
        yield f"mixed store {seed + 1}", old, [*(sea.looks(5) if cut else []), *new, *sea.looks(5), ["tidy"], *sea.looks(4)], False


def play(root):
    """Runs all jobs and returns what is wrong first, or nothing."""
    named, old_jobs, new_jobs = list(jobs()), [], []
    for number, (_, old, new, _) in enumerate(named):
        store = root / f"store{number}"
        for steps, into in ((old, old_jobs), (new, new_jobs)):
            argvs = []
            for step in steps:
                if isinstance(step, str):
                    path = root / f"pass-{number}-{len(old_jobs)}-{len(argvs)}.txt"
                    path.write_text(step)
                    step = ["take", str(path)]
                argvs.append(step)
            into.append({"store": str(store), "steps": argvs})
    shutil.copytree(SHIPPED / "data" / "store", root / "store0")
    old_jobs[0]["steps"] = []
    made = passcheck.probe(SHIPPED, HERE / "drive.py", old_jobs, timeout=100)
    assert made and all(step["code"] == 0 for steps in made for step in steps), "the shipped version can't make the old stores"
    stores, read_only = {}, []
    for number, (name, old, _, locked) in enumerate(named):
        store = root / f"store{number}"
        model = Model()
        for step in old:
            if isinstance(step, str):
                model.take(step)
        files = {path.relative_to(store).as_posix(): path.read_text() for path in store.rglob("*") if path.is_file()}
        assert held_in(files) == model.held, f"the shipped version lost a reading in {name}, so that nobody could get it back"
        stores[number] = model, files
        if locked:
            read_only += [path for path in (store, *store.rglob("*"))]
    for path in read_only:
        path.chmod(0o555 if path.is_dir() else 0o444)
    try:
        told = passcheck.probe(WORK, HERE / "drive.py", new_jobs, timeout=100)
    finally:
        for path in read_only:
            path.chmod(0o755 if path.is_dir() else 0o644)
    if told is None:
        return "swellbook can't be run, or ends or never ends in the middle of a command"
    for number, (name, _, new, _) in enumerate(named):
        for step, argv, result in zip(new, new_jobs[number]["steps"], told[number]):
            reason = judge(step, argv, result, *stores[number])
            if reason:
                what = "take" if isinstance(step, str) else " ".join(argv)
                return f"{name}: {what}: {reason}".replace(f"{root}/", "")
    return ""


def judge(step, argv, result, model, files):
    """What is wrong with one step, or nothing. Keeps `files` up to date."""
    if result["code"] != 0:
        return f"it ended with {result['code']} {result['err']}"
    segments = [name for name in files if name.endswith(".seg")]
    for name in result["gone"]:
        del files[name]
    changed = [name for name in result["wrote"] if name in segments]
    files.update(result["wrote"])
    fresh = [name for name in result["wrote"] if name.endswith(".seg") and name not in changed]
    if argv[0] in ("take", "tidy"):
        want = [f"{Path(argv[1]).name}: {model.take(step)} readings"] if argv[0] == "take" else [f"{len(segments)} segments"]
        if changed:
            return f"{changed[0]} was there before and has been changed"
        for name in fresh:
            reason = wrong_segment(files[name])
            if reason:
                return f"the new {name} {reason}"
        left = len([name for name in files if name.endswith(".seg")])
        if left > (8 if argv[0] == "take" else 1):
            return f"there are {left} segments after it"
        held = held_in(files)
        if held != model.held:
            buoy, time = min(key for key in {*held, *model.held} if held.get(key) != model.held.get(key))
            return f"the files of the store have {held.get((buoy, time))} for {buoy} at {show(time)}, not {model.held.get((buoy, time))}"
    else:
        if result["wrote"] or result["gone"]:
            return f"it only looks, but it changes the store: {', '.join([*result['wrote'], *result['gone']])}"
        want = list(model.lines(argv))
    got = result["out"].splitlines()
    for number, (one, other) in enumerate(zip(got, want), 1):
        if one != other:
            return f"line {number} is {one!r}, not {other!r}"
    return f"{len(got)} lines, not {len(want)}" if len(got) != len(want) else ""


def verdict():
    for folder in ("docs", "data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if path.is_file() and "__pycache__" not in name.parts and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
                return f"{name} is changed or gone"
    with tempfile.TemporaryDirectory() as folder:
        reason = play(Path(folder).resolve())
        if reason:
            return reason
    for test in sorted((SHIPPED / "tests").glob("test_*.py")):
        name = f"tests.{test.stem}"
        if not tests_pass(name):
            return f"{name} doesn't pass any more"
    return ""


def tests_pass(name):
    import re
    import subprocess
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", passcheck.LAUNCHER, str(WORK), name], cwd=WORK, capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return False
    return res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) is not None and "OK" in res.stderr


reason = verdict()
passcheck.finish(not reason, reason)
