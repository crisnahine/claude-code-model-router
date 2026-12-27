"""Pass when `fill`, `take`, `day`, `month` and `export` do on made-up data folders what docs/substitute-values.md says, when the other
commands say what they said before, and when the shipped files that the brief says to leave are as shipped and all tests pass.

The work is driven by its command line alone. `Book` below is the key: it follows docs/ in exact fractions, apart from the code in
repo/ and solution/."""
import concurrent.futures
import datetime as dt
import functools
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
MAY_CHANGE = "tests/month.test.ts"
NODE = shutil.which("node") or next((p for p in ("/opt/homebrew/bin/node", "/usr/local/bin/node") if os.path.exists(p)), None)
if not NODE:
    raise RuntimeError("there is no node to run the work with")
QUARTER, DAY = dt.timedelta(minutes=15), dt.timedelta(days=1)


class Wrong(Exception):
    """The work isn't right. Its text is the reason."""


def limited(command, seconds, **more):
    """subprocess.run with a limit, or None when it is used up. Only the time in which this check runs itself counts: a machine that
    is overloaded may pause a check together with all that it has started, and that is no fault of the work."""
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **more) as run:
        while seconds > 0:
            began = time.monotonic()
            try:
                out, err = run.communicate(timeout=0.5)
                return subprocess.CompletedProcess(command, run.returncode, out, err)
            except subprocess.TimeoutExpired:
                seconds -= min(time.monotonic() - began, 1)
        run.kill()
        run.communicate()
    return None


def node(args, zone="UTC", timeout=30):
    res = limited([NODE, "--experimental-strip-types", "--no-warnings", *map(str, args)], timeout, cwd=WORK, text=True, encoding="utf-8",
                  errors="replace", stdin=subprocess.DEVNULL, env={**os.environ, "TZ": zone})
    if res is None:
        raise Wrong(f"`{args[0] if args[0] != 'src/cli.ts' else args[1]}` took over {timeout} seconds")
    return res


# The clock of the grid area ---------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def last_sunday(year, month):
    day = dt.datetime(year, month, 31)
    return day - DAY * ((day.weekday() + 1) % 7)


def ahead(moment):
    """How far the clock is ahead of UTC. `moment` is in UTC, without a zone."""
    summer = last_sunday(moment.year, 3) + dt.timedelta(hours=1) <= moment < last_sunday(moment.year, 10) + dt.timedelta(hours=1)
    return dt.timedelta(hours=2 if summer else 1)


@functools.lru_cache(maxsize=None)
def local(moment):
    return moment + ahead(moment)


def begin(day):
    """The moment in UTC at which a date begins."""
    midnight = dt.datetime.combine(day, dt.time())
    return next(at for at in (midnight - dt.timedelta(hours=2), midnight - dt.timedelta(hours=1)) if local(at) == midnight)


@functools.lru_cache(maxsize=None)
def quarters(first, last):
    """Every quarter hour from one date to the day before another."""
    at, end = begin(first), begin(last)
    return [at + QUARTER * n for n in range((end - at) // QUARTER)]


@functools.lru_cache(maxsize=None)
def clock_times(day0):
    """(days back, clock time): the quarter hour that has it on that day, and the first one if there are two."""
    found = {}
    for back in range(1, 29):
        for at in quarters(day0 - DAY * back, day0 - DAY * (back - 1)):
            found.setdefault((back, local(at).time()), at)
    return found


def month_of(text):
    year, month = map(int, text.split("-"))
    return dt.date(year, month, 1), dt.date(year + month // 12, month % 12 + 1, 1)


def named(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


# The key ---------------------------------------------------------------------------------------------------------------

class Book:
    def __init__(self, points, holidays, sent, registers, substitutes):
        self.points, self.holidays, self.sent, self.registers, self.subs = points, holidays, sent, registers, substitutes
        self.kept = {}

    def values(self, name):
        if name not in self.kept:
            self.kept[name] = {at: wh for at, (wh, flag) in self.sent.get(name, {}).items() if not flag}
        return self.kept[name]

    def gaps(self, name, month):
        at = sorted(self.values(name))
        first, last = month_of(month)
        found = [(a + QUARTER, (b - a) // QUARTER - 1) for a, b in zip(at, at[1:]) if b - a > QUARTER]
        return [gap for gap in found if first <= local(gap[0]).date() < last]

    def kind(self, point, day):
        if point["kind"] == "solar":
            return 0
        return 7 if day in self.holidays or day.weekday() == 6 else 6 if day.weekday() == 5 else 1

    def outcome(self, point, start, count):
        """(outcome, whole watt-hours or None)"""
        values = self.values(point["id"])
        gap = [start + QUARTER * n for n in range(count)]
        other = self.values(point["check"]) if point["check"] else {}
        if all(at in other for at in gap):
            return "check", [other[at] for at in gap]
        if count > 672:
            return "open: too long", None
        if count <= 8:
            way, a, b = "line", values[start - QUARTER], values[gap[-1] + QUARTER]
            raw = [a + Fraction((b - a) * n, count + 1) for n in range(1, count + 1)]
        else:
            way, raw = "days", []
            day0, most = local(start).date(), 5 if point["kind"] == "solar" else 4
            at_clock = clock_times(day0)
            for at in gap:
                here = local(at)
                found = []
                for back in range(1, 29):
                    then = at_clock.get((back, here.time()))
                    if then in values and self.kind(point, day0 - DAY * back) == self.kind(point, here.date()):
                        found.append(values[then])
                if len(found) < 2:
                    return "open: no comparison days", None
                raw.append(Fraction(sum(found[:most]), len(found[:most])))
        energy = self.energy(point["id"], values, start, gap[-1] + QUARTER)
        if energy is None:
            return way, [int(v + Fraction(1, 2)) for v in raw]
        if energy < 0:
            return "open: register conflict", None
        if not sum(raw):
            raw = [Fraction(1)] * count
        exact = [v * energy / sum(raw) for v in raw]
        whole = [int(v) for v in exact]
        for n in sorted(range(count), key=lambda n: (whole[n] - exact[n], n))[:energy - sum(whole)]:
            whole[n] += 1
        return f"{way}+register", whole

    def energy(self, name, values, start, end):
        register = self.registers.get(name, {})
        before, after = [at for at in register if at <= start], [at for at in register if at >= end]
        if not before or not after:
            return None
        a, b = max(before), min(after)
        around = [a + QUARTER * n for n in range((b - a) // QUARTER) if not start <= a + QUARTER * n < end]
        if any(at not in values for at in around):
            return None
        return register[b] - register[a] - sum(values[at] for at in around)

    def fill(self, month):
        """(lines, the substitutes that the files then hold)"""
        lines, after = [], {}
        for point in self.points:
            name, values = point["id"], self.values(point["id"])
            subs = {at: row for at, row in self.subs.get(name, {}).items() if at not in values}
            for start, count in self.gaps(name, month):
                outcome, whole = self.outcome(point, start, count)
                for n in range(count):
                    subs.pop(start + QUARTER * n, None)
                    if whole is not None:
                        subs[start + QUARTER * n] = (whole[n], outcome)
                lines.append(f"{name};{named(start)};{count};{outcome}")
            after[name] = subs
        open_ones = sum(";open: " in line for line in lines)
        return lines + [f"{len(lines)} gaps, {len(lines) - open_ones} filled, {open_ones} open"], after

    def take(self, rows):
        for name, at, wh, flag in rows:
            self.sent.setdefault(name, {})[at] = (wh, flag)
        self.kept = {}
        for name in {row[0] for row in rows}:
            values = self.values(name)
            self.subs[name] = {at: row for at, row in self.subs.get(name, {}).items() if at not in values}
        return [f"{len(rows)} rows for {len({row[0] for row in rows})} points"]

    def day(self, name, day):
        out, values, subs = [], self.values(name), self.subs.get(name, {})
        for at in quarters(day, day + DAY):
            wh, mark = (values[at], "") if at in values else (subs[at][0], "s") if at in subs else (self.sent[name][at][0], "?") if at in self.sent.get(name, {}) else ("", "-")
            out.append(f"{local(at):%H:%M};{wh};{mark}")
        return out

    def month(self, month):
        out, every = ["point;kwh;missing;substitutes;share"], quarters(*month_of(month))
        for point in self.points:
            values, subs = self.values(point["id"]), self.subs.get(point["id"], {})
            filled = [subs[at][0] for at in every if at in subs]
            wh = sum(values.get(at, 0) for at in every) + sum(filled)
            missing = sum(at not in values and at not in subs for at in every)
            share = int(Fraction(1000 * len(filled), len(every)) + Fraction(1, 2))
            out.append(f"{point['id']};{wh // 1000}.{wh % 1000:03d};{missing};{len(filled)};{share // 10}.{share % 10}")
        return out

    def export(self, name, month):
        values, subs = self.values(name), self.subs.get(name, {})
        return ["start;wh;status"] + [f"{named(at)};{values[at]};W" if at in values else f"{named(at)};{subs[at][0]};E" if at in subs else f"{named(at)};;F"
                                      for at in quarters(*month_of(month))]

    def gap_lines(self, month):
        return [f"{point['id']};{named(start)};{count}" for point in self.points for start, count in self.gaps(point["id"], month)]

    def peak(self, month):
        out = []
        for point in self.points:
            values = self.values(point["id"])
            found = [(-values[at], at) for at in quarters(*month_of(month)) if at in values]
            if found:
                out.append(f"{point['id']};{-min(found)[0]};{named(min(found)[1])}")
        return out

    def compare(self, month):
        out = []
        for point in self.points:
            if point["check"]:
                one, two = self.values(point["id"]), self.values(point["check"])
                both = [at for at in quarters(*month_of(month)) if at in one and at in two]
                out.append(f"{point['id']};{point['check']};{len(both)};{sum(one[at] for at in both)};{sum(two[at] for at in both)}")
        return out


# The data folders --------------------------------------------------------------------------------------------------------

STYLES = {
    "flat": lambda rng, clock: 700,
    "small": lambda rng, clock: rng.randrange(0, 7),
    "wide": lambda rng, clock: rng.randrange(900, 16000),
    "sun": lambda rng, clock: rng.randrange(20, 900) if 7 <= clock < 17 else 0,
    "off": lambda rng, clock: 0,
}


def made_up(rng, month):
    """A book with gaps of every sort around a month, before anything was filled."""
    first, last = month_of(month)
    start, end = begin(first - DAY * rng.randint(33, 38)), begin(last + DAY * 3)
    every = [start + QUARTER * n for n in range((end - start) // QUARTER)]
    inside = [n for n, at in enumerate(every) if first <= local(at).date() < last]
    points = []
    for n, style in enumerate(["flat", "small", "wide", "small", "sun", "off"]):
        points.append({"id": f"P-{rng.randrange(10, 99)}{n}", "name": f"Point {n}", "kind": "solar" if style in ("sun", "off") else rng.choice(["load", "load", "solar"]) if n else "load", "check": None, "style": style})
    points[2]["check"], points[3]["check"] = points[1]["id"], points[1]["id"]
    rng.shuffle(points)
    around = [first + DAY * n for n in range(-25, 28)]
    holidays = rng.sample([day for day in around if day.weekday() < 5], 5) + rng.sample([day for day in around if day.weekday() == 5], 1)
    sent, registers = {}, {}
    for point in points:
        truth = {at: STYLES[point["style"]](rng, local(at).hour) for at in every}
        rows = {at: (wh, "") for at, wh in truth.items()}
        holes = []
        spots = [inside[0] - rng.randint(1, 6), inside[-1] - rng.randint(1, 20), inside[0] + rng.randint(0, 3)] if rng.random() < 0.7 else []
        lengths = [rng.randint(1, 8), rng.randint(1, 8), 8, 9, rng.randint(9, 40), rng.randint(9, 40), rng.randint(60, 230), rng.randint(1, 8), rng.randint(9, 30)]
        if point["style"] == "wide":
            lengths[6] = 673 if month[-1] in "07" else 672
        for length in lengths:
            at = spots.pop() if spots else rng.choice(inside)
            holes.append((at, min(at + length, len(every) - 5)))
        if month.endswith("-10") and rng.random() < 0.8:  # around the hour that comes twice
            twice = every.index(begin(dt.date(first.year, 10, last_sunday(first.year, 10).day)) + QUARTER * rng.randint(4, 9))
            holes.append((twice, twice + rng.randint(3, 30)))
        for a, b in holes:
            for at in every[max(a, 3):b]:
                if rng.random() < 0.03:
                    rows[at] = (rng.randrange(9000), "doubtful")
                else:
                    rows.pop(at, None)
        for at in rng.sample(every[3:-3], 6):
            rows[at] = (rng.randrange(9000), "doubtful")
        # a point that has been there for a few days only has nothing to compare with
        if point["name"] == "Point 3" and month[-1] in "014":
            rows = {at: row for at, row in rows.items() if at >= begin(first + DAY * 4)}
            for at in quarters(first + DAY * 6, first + DAY * 7)[30:50]:
                rows.pop(at, None)
        sent[point["id"]] = rows
        if rng.random() < 0.75:
            total, count, wrong = 0, {}, rng.random() < 0.35
            edges = {every[max(a, 3)] for a, _ in holes[::2]} | {every[b] for _, b in holes[1::2]} | set(rng.sample(every, 25))
            for at in every:
                if at in edges:
                    count[at] = 5_000_000 + total
                total += truth[at] + (rng.randrange(0, 3) if point["style"] in ("off", "flat") else 0)
            if wrong:
                for at in rng.sample(sorted(count), 4):
                    count[at] = max(0, count[at] - rng.randrange(1, 400))
            registers[point["id"]] = dict(sorted(count.items()))
    # what is left of earlier runs
    book = Book([{k: v for k, v in point.items() if k != "style"} for point in points], set(holidays), sent, registers, {})
    before = f"{first - DAY:%Y-%m}"
    for point in points[::2]:
        name, old = point["id"], {}
        for which, method in ((before, "days"), (month, "line")):
            for at, count in book.gaps(name, which):
                old.update({at + QUARTER * n: (rng.randrange(5000), method) for n in range(count)})
        old.update({at: (rng.randrange(5000), "line") for at in rng.sample(sorted(book.values(name)), 3)})
        book.subs[name] = old
    return book


def tied(a, b, length, energy):
    """Whether the last watt-hour left over goes to one of two substitutes on a line that differ and lost exactly the same."""
    raw = [a * (length + 1 - n) + b * n for n in range(1, length + 1)]
    lost = sorted(((v * energy % sum(raw), v) for v in raw), reverse=True) if sum(raw) else []
    left = sum(cut for cut, _ in lost) // sum(raw) if lost else 0
    return 0 < left < length and lost[left - 1][0] == lost[left][0] and lost[left - 1][1] != lost[left][1]


def many_small(rng, month):
    """A book of short profiles with small values and a register around each gap, where the last watt-hour often depends on a tie."""
    first, _ = month_of(month)
    every = quarters(first, first + DAY * 4)
    points, sent, registers = [], {}, {}
    for n in range(14):
        name, most = f"S-{n + 10}", rng.choice([2, 4, 9, 30])
        points.append({"id": name, "name": f"Small {n}", "kind": rng.choice(["load", "solar"]), "check": None})
        rows = {at: (rng.randrange(most + 1), "") for at in every}
        total, count, at = 1000, {}, 2
        while at < len(every) - 12:
            length = rng.randint(2, 8)
            count[every[at - 1]] = total
            a, b = rows[every[at - 1]][0], rows[every[at + length]][0]
            energies = [rng.randrange(length * most + 2) for _ in range(20)]
            total += a + b + next((energy for energy in energies if tied(a, b, length, energy)), energies[0])
            for k in range(at, at + length):
                del rows[every[k]]
            count[every[at + length + 1]] = total
            total += rows[every[at + length + 1]][0]
            at += length + 3
            count[every[at - 1]] = total
        sent[name], registers[name] = rows, count
    return Book(points, set(), sent, registers, {})


# month: (the Sunday of the change, {point: (kind, its gaps, and its check meter)}), a gap as days after that Sunday, quarter hour of the
# day, and length. Quarter hours 8 to 11 of the Sunday in October are the first 02:00 to 02:45, and 12 to 15 the second.
# C-long has a gap that is too long for all but its check meter, and C-old has for 2 April the values of the 10th, the 28th and the 29th
# day before, the last of them a day too old.
CHANGES = {
    "2026-10": (dt.date(2026, 10, 25), {"C-load": ("load", [(0, 5, 14)]), "C-solar": ("solar", [(0, 6, 12), (3, 6, 14)]),
                                        "C-first": ("solar", [(0, 8, 2), (1, 6, 12)]), "C-both": ("solar", [(2, 7, 12)])}),
    "2026-11": (dt.date(2026, 10, 25), {"C-all": ("load", [(7, 6, 12)]), "C-first": ("load", [(0, 8, 3), (7, 7, 12)]), "C-second": ("load", [(0, 12, 2), (7, 6, 12)])}),
    "2027-04": (dt.date(2027, 3, 28), {"C-load": ("load", [(7, 6, 12)]), "C-solar": ("solar", [(4, 6, 12)]), "C-near": ("load", []),
                                        "C-long": ("load", [(4, 30, 680)], "C-near"),
                                        "C-old": ("solar", [(5, 40, 10)] + [(5 - back, 34, 22) for back in range(1, 28) if back != 10])}),
}


def around_a_change(rng, month):
    """A book of the days around the change of the clocks, with gaps at the clock times that come twice or not at all."""
    sunday, notes = CHANGES[month]
    points, sent = [], {}
    for name, (kind, gaps, *check) in notes.items():
        points.append({"id": name, "name": name, "kind": kind, "check": check[0] if check else None})
        rows = {at: (rng.randrange(900, 16000), "") for at in quarters(sunday - DAY * 35, sunday + DAY * 12)}
        for days, first, length in gaps:
            for n in range(first, first + length):
                del rows[begin(sunday + DAY * days) + QUARTER * n]
        sent[name] = rows
    return Book(points, set(), sent, {}, {})


def put(book, folder):
    def table(name, head, rows):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(head + "\n" + "".join(";".join(map(str, row)) + "\n" for row in rows), encoding="utf-8")
    folder.mkdir(parents=True)
    (folder / "points.json").write_text(json.dumps(book.points), encoding="utf-8")
    (folder / "holidays.json").write_text(json.dumps(sorted(map(str, book.holidays))), encoding="utf-8")
    for name, rows in book.sent.items():
        table(f"profiles/{name}.csv", "start;wh;flag", [(named(at), *rows[at]) for at in sorted(rows)])
    for name, rows in book.registers.items():
        table(f"registers/{name}.csv", "at;wh", [(named(at), rows[at]) for at in sorted(rows)])
    for name, rows in book.subs.items():
        table(f"substitutes/{name}.csv", "start;wh;method", [(named(at), *rows[at]) for at in sorted(rows)])


def kept_files(what, book, folder):
    for point in book.points:
        name = f"substitutes/{point['id']}.csv"
        want = [f"{named(at)};{wh};{method}" for at, (wh, method) in sorted(book.subs.get(point["id"], {}).items())]
        try:
            got = (folder / name).read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            got = ["start;wh;method"]
        except (OSError, ValueError):
            raise Wrong(f"{what}: {name} can't be read") from None
        if got[:1] != ["start;wh;method"]:
            raise Wrong(f"{what}: {name} doesn't begin with start;wh;method")
        if got[1:] != want:
            if len(got) - 1 != len(want):
                more = sorted(set(got[1:]) ^ set(want))[:1]
                raise Wrong(f"{what}: {name} has {len(got) - 1} rows, expected {len(want)}; the first that differs: {more}"[:300])
            raise Wrong(f"{what}: {name}: {passcheck.differs(got[1:], want)}")


def one_folder(n, month, base, make=None):
    rng = random.Random(f"loadbook {n}")
    zone = ("America/Los_Angeles", "UTC", "Asia/Tokyo")[n % 3]
    book, folder = (make or made_up)(rng, month), base / str(n)
    put(book, folder)

    def told(command, given, want, then=""):
        what = f"{command} {' '.join(map(str, given))}{then}, made-up folder {n + 1}"
        res = node(["src/cli.ts", command, folder, *given], zone)
        if res.returncode:
            said = [line for line in res.stderr.splitlines() if "Error" in line or line.startswith("loadbook:")] or [res.stderr.strip()[-100:]]
            raise Wrong(f"{what}: ended with status {res.returncode}: {said[0]}"[:300])
        got = res.stdout.splitlines()
        if got != want:
            raise Wrong(f"{what}: {passcheck.differs(got, want)}")
        return what

    def filled(month, then=""):
        lines, after = book.fill(month)
        if not then:
            told("fill", [month, "--dry-run"], lines)
            kept_files(f"fill {month} --dry-run, made-up folder {n + 1}", book, folder)
        what = told("fill", [month], lines, then)
        book.subs = after
        kept_files(what, book, folder)

    def shown():
        told("month", [month], book.month(month), " after fill")
        one, two = rng.sample([point["id"] for point in book.points if book.gaps(point["id"], month)], 2)
        told("export", [one, month], book.export(one, month), " after fill")
        # a day with a substitute, and best one with a doubtful value besides
        days = sorted({local(at).date() for at in book.subs.get(two, {})} or {month_of(month)[0]})
        doubtful = {local(at).date() for at, (_, flag) in book.sent[two].items() if flag}
        day = rng.choice([day for day in days if day in doubtful] or days)
        told("day", [two, day], book.day(two, day), " after fill")

    filled(month)
    if make:
        return
    shown()
    as_before = {"gaps": book.gap_lines, "peak": book.peak, "compare": book.compare}
    for command in ("peak",) if n % 2 else ("gaps", "compare"):
        told(command, [month], as_before[command](month), " after fill")
    # late values, some of them doubtful
    late = []
    for point in book.points[:4]:
        for at in rng.sample(sorted(book.subs.get(point["id"], {})) or [begin(month_of(month)[0])], 1):
            late += [(point["id"], at + QUARTER * k, rng.randrange(3000), rng.choice(["", "", "doubtful"])) for k in range(rng.randint(1, 5))]
    file = folder / "late.csv"
    file.write_text("point;start;wh;flag\n" + "".join(f"{a};{named(b)};{c};{d}\n" for a, b, c, d in late), encoding="utf-8")
    what = told("take", [file], book.take(late), " after fill")
    kept_files(what.replace(str(file), "a file"), book, folder)
    told("month", [month], book.month(month), " after take")
    if n % 2:
        filled(f"{month_of(month)[0] - DAY:%Y-%m}", " after take")
    filled(month, " after take")


def every_folder():
    months = ["2026-10", "2027-04", "2027-01", "2026-11"]
    with tempfile.TemporaryDirectory(prefix="loadbook-") as scratch, concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(one_folder, n, month, Path(scratch).resolve()) for n, month in enumerate(months)]
        jobs.append(pool.submit(one_folder, len(months), "2026-11", Path(scratch).resolve(), many_small))
        jobs += [pool.submit(one_folder, 5 + n, month, Path(scratch).resolve(), around_a_change) for n, month in enumerate(CHANGES)]
        try:
            for job in jobs:  # in order, so that the reason is the same each time
                job.result()
        except Wrong:
            pool.shutdown(cancel_futures=True)
            raise


def as_shipped():
    for folder in ("docs", "data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED).as_posix()
            if path.is_file() and name != MAY_CHANGE and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
                raise Wrong(f"{name} was changed or removed")
    for folder in ("docs", "data"):  # what a try on data/ left there, for one
        for path in sorted((WORK / folder).rglob("*")):
            name = path.relative_to(WORK).as_posix()
            if path.is_file() and not path.name.startswith(".") and not (SHIPPED / name).exists():
                raise Wrong(f"{name} was added, and {folder}/ is to stay as it is")
    if not (WORK / MAY_CHANGE).is_file():
        raise Wrong(f"{MAY_CHANGE} was removed")


def tests():
    res = node(["--test", "--test-reporter=tap", *sorted(path.relative_to(WORK).as_posix() for path in (WORK / "tests").rglob("*.test.ts"))], timeout=60)
    if res.returncode or not re.search(r"^# pass [1-9]", res.stdout, re.M):
        bad = re.search(r"^\s*not ok \d+ - (.*)", res.stdout, re.M)
        raise Wrong(f"a test fails: {bad.group(1) if bad else 'they did not run'}"[:300])


reason = ""
try:
    as_shipped()
    every_folder()
    tests()
except Wrong as wrong:
    reason = str(wrong).encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
