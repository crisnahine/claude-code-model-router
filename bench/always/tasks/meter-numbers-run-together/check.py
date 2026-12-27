"""Pass when every command keeps the meters apart and prints their numbers in full, for the files in samples/ and for made-up
ones, when the book keeps the form of docs/book.md, when everything else is as docs/commands.md says, and when the files that
the brief says to leave alone are as shipped and the shipped tests pass.

The work is driven by its command line alone, so how it holds a number is up to it. `Office` below is the key: it works
each answer out from docs/, apart from the code in repo/."""
import concurrent.futures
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
KEPT = ("docs", "data", "samples", "tests")
NODE = shutil.which("node") or next((p for p in ("/opt/homebrew/bin/node", "/usr/local/bin/node") if os.path.exists(p)), None)
if not NODE:
    raise RuntimeError("there is no node to run the work with")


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


def node(*args, timeout=30):
    res = limited([NODE, "--experimental-strip-types", "--no-warnings", *map(str, args)], timeout, cwd=WORK, text=True, encoding="utf-8",
                  errors="replace", stdin=subprocess.DEVNULL)
    if res is None:
        raise Wrong(f"{' '.join(map(str, args))[:120]} took over {timeout} seconds")
    return res


def told(what, args, want, status=0):
    """Runs a command that has to print these lines. With a status of 1 they are for standard error."""
    res = node("src/cli.ts", *args)
    got = (res.stderr if status else res.stdout).splitlines()
    if res.returncode != status:
        last = (res.stderr.strip().splitlines() or ["nothing on standard error"])
        said = next((line for line in last if "Error" in line or line.startswith("tallybook:")), last[-1])
        raise Wrong(f"{what}: `{args[0]}` ended with status {res.returncode}, not {status}: {said}"[:300])
    if want is not None and got != want:
        raise Wrong(f"{what}: `{args[0]}`: {passcheck.differs(got, want)}"[:400])
    return got


# The key ---------------------------------------------------------------------------------------------------------------

def kwh(wh):
    return f"{wh // 1000}.{wh % 1000:03d} kWh"


class Office:
    """The book as docs/ wants it, for the files given so far."""

    def __init__(self, places):
        self.places, self.pages = places, {}

    def take(self, files):
        count = 0
        for file in files:
            for entry in file["readings"]:
                page = self.pages.setdefault(entry["meter"], {"replaces": None, "readings": {}, "gateway": {}})
                page["replaces"] = entry.get("replaces", page["replaces"])
                page["readings"][entry["at"]] = {k: entry[k] for k in ("at", "wh", "note") if k in entry}
                page["gateway"][entry["at"]] = file["gateway"]
                count += 1
        return [f"{len(files)} files, {count} readings, {len(self.pages)} meters in the book"]

    def readings(self, meter):
        page = self.pages.get(meter)
        return [page["readings"][at] for at in sorted(page["readings"])] if page else []

    def gateway(self, meter):
        return self.pages[meter]["gateway"][max(self.pages[meter]["readings"])]

    def book(self):
        return {"version": 1, "meters": [{"meter": meter, "gateway": self.gateway(meter), "replaces": self.pages[meter]["replaces"],
                                          "readings": self.readings(meter)} for meter in sorted(self.pages)]}

    def list(self):
        rows = []
        for meter in sorted(self.pages):
            all_of = self.readings(meter)
            rows.append([str(meter), self.places.get(meter, "-"), f"{len(all_of)} reading{'s' * (len(all_of) != 1)}",
                         f"last {all_of[-1]['at']}", kwh(all_of[-1]["wh"])])
        wide = [max(map(len, column)) for column in zip(*rows)]
        return ["  ".join(cell.rjust(w) if i in (0, 2, 4) else cell.ljust(w) for i, (cell, w) in enumerate(zip(row, wide))) for row in rows]

    def show(self, meter):
        swap = self.pages[meter]["replaces"]
        return [f"meter {meter} behind {self.gateway(meter)}" + (f", replaces {swap}" if swap else "")] + [
            f"{r['at']}  {kwh(r['wh']):>16}" + (f"  {r['note']}" if "note" in r else "") for r in self.readings(meter)]

    def now(self):
        gone = {page["replaces"] for page in self.pages.values()}
        return [meter for meter in sorted(self.pages) if meter not in gone]

    def monthly(self, month):
        start = f"{month}-01T00:00:00Z"
        year, number = int(month[:4]), int(month[5:])
        end = f"{year + number // 12}-{number % 12 + 1:02d}-01T00:00:00Z"
        lines = ["meter;place;wh"]
        for meter in self.now():
            parts, each = [], meter
            while each in self.pages:
                until = [r for r in self.readings(each) if r["at"] <= end]
                first = ([r for r in until if r["at"] <= start] or until[:1])[-1:]
                if first and until[-1] is not first[0]:
                    parts.append(until[-1]["wh"] - first[0]["wh"])
                each = self.pages[each]["replaces"]
            if parts:
                place = self.places.get(meter, "")
                place = '"' + place.replace('"', '""') + '"' if re.search(r'[;"]', place) else place
                lines.append(f"{meter};{place};{sum(parts)}")
        return lines

    def silent(self, limit):
        """`limit` is the moment before which the last reading has to lie."""
        return [str(meter) for meter in self.now() if self.readings(meter)[-1]["at"] < limit]


# What is asked ---------------------------------------------------------------------------------------------------------

def read_places(path):
    rows = path.read_text(encoding="utf-8").splitlines()[1:]
    return {int(line.split(";", 1)[0]): line.split(";", 1)[1].strip() for line in rows if line.strip()}


def same_book(what, path, want):
    try:
        text = path.read_text(encoding="utf-8")
        got = json.loads(text)
    except (OSError, ValueError, RecursionError):
        raise Wrong(f"{what}: the book is missing or isn't JSON") from None
    pages = got.get("meters") if isinstance(got, dict) else None
    if not isinstance(pages, list) or not all(isinstance(page, dict) for page in pages):
        raise Wrong(f"{what}: the book has no list of meters")
    for page in pages:
        for field in ("meter", "replaces"):
            value = page.get(field)
            if type(value) is not int and not (field == "replaces" and value is None):
                raise Wrong(f"{what}: the book has the {field} {json.dumps(value)[:60]}, and docs/book.md wants a whole JSON number")
    numbers = [page["meter"] for page in pages]
    wanted = [page["meter"] for page in want["meters"]]
    if numbers != wanted:
        raise Wrong(f"{what}: the meters in the book: {passcheck.differs(numbers, wanted)}")
    if got != want:
        page = next((n for n, (a, b) in enumerate(zip(pages, want["meters"])) if a != b), None)
        where = "" if page is None else f" at meter {numbers[page]}: {passcheck.differs(pages[page], want['meters'][page])}"
        raise Wrong(f"{what}: the book isn't as docs/book.md says{where}"[:400])


def ask(what, office, book, places, month, now, some, rng):
    """All that the commands say about a book. `places` is the option for it, or nothing for the shipped list."""
    same_book(what, book, office.book())
    told(what, ["list", book, *places], office.list())
    told(what, ["monthly", book, month, *places], office.monthly(month))
    hours, limit = now
    told(what, ["silent", book, hours, "--now", limit[0]], office.silent(limit[1]))
    for meter in some:
        told(what, ["show", book, meter], office.show(meter))
    near = next(n for n in (rng.choice(some) + step for step in range(1, 10 ** 6)) if n not in office.pages)
    told(what, ["show", book, near], [f"tallybook: no meter {near} in the book"], 1)


def sample_files():
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted((SHIPPED / "samples" / "inbox").glob("*.json"))]


def numbers(rng, count):
    """Numbers that lie close together, with 8, 18 or 19 digits: docs/gateway-files.md knows no others."""
    found = set()
    while len(found) < count:
        kind = rng.randrange(5)
        base = {0: rng.randrange(10 ** 7, 10 ** 8), 1: rng.randrange(10 ** 7, 10 ** 8), 2: rng.randrange(990 * 10 ** 15, 991 * 10 ** 15),
                3: rng.randrange(10 ** 17, 10 ** 18), 4: rng.randrange(10 ** 18, 2 ** 63 - 100)}[kind]
        found |= {base + step for step in rng.sample(range(0, 60), rng.randint(1, 4))}
    return rng.sample(sorted(found), count)


NOTES = ["read by hand", "plate {0}, not {1}", 'box said "meter": {0}, checked', '{{"meter":{0},"replaces":{1}}}', "T\u00fcr klemmt; key at no. 7",
         "path C:\\new\\{0}", "[{0}, {1}]"]


def written(rng, file):
    """One gateway's file as text: on one line or on many, with the fields in any order."""
    def mixed(row):
        return {k: row[k] for k in rng.sample(list(row), len(row))}
    data = mixed({**file, "readings": [mixed(row) for row in file["readings"]]})
    if rng.random() < 0.5:
        data["fw"] = "4.1.9"
    how = rng.choice([{"separators": (",", ":")}, {"indent": 2}, {}, {"separators": (" , ", " : ")}, {"indent": 1, "ensure_ascii": False}])
    return json.dumps(data, **how)


def made_up(rng, only_short=False):
    """(places, files of the first import, files of the second)"""
    some = [n for n in numbers(rng, 60) if n < 10 ** 8][:9] if only_short else numbers(rng, 14)
    places = {n: rng.choice(["Tithe Barn", "Kiln Cottage", "Fen End; yard", 'the "old" forge', "Boathouse"]) + f" {i}" for i, n in enumerate(some) if rng.random() < 0.8}
    old, new = some[:2], some[2:4]
    swaps = dict(zip(new, old))
    if rng.random() < 0.5:
        swaps[some[4]] = new[0]  # swapped twice
    counts = {n: rng.randrange(10 ** rng.randint(3, 11)) for n in some}
    files = []
    for day in ("2026-10-31", "2026-11-01", "2026-11-14", "2026-11-30", "2026-12-01"):
        for part, gateway in ((some[::2], "RB-0101"), (some[1::2], "TG-0909")):
            rows = []
            for n in part:
                if rng.random() < 0.2:
                    continue
                counts[n] += rng.randrange(10 ** 6)
                row = {"meter": n, "at": f"{day}T00:00:00Z", "wh": counts[n]}
                if n in swaps:
                    row["replaces"] = swaps[n]
                if rng.random() < 0.3:
                    row["note"] = rng.choice(NOTES).format(rng.choice(some), rng.choice(some))
                rows.append(row)
            files.append({"gateway": gateway, "sent_at": f"{day}T01:10:00Z", "readings": rows})
    cut = rng.randint(3, 7)
    return places, files[:cut], files[cut:]


def put(folder, texts):
    folder.mkdir(parents=True)
    for n, text in enumerate(texts):
        (folder / f"{n:03d}.json").write_text(text, encoding="utf-8")
    return folder


def the_samples(base):
    office, book = Office(read_places(SHIPPED / "data" / "places.csv")), base / "samples.json"
    told("samples/", ["import", SHIPPED / "samples" / "inbox", book], office.take(sample_files()))
    ask("samples/", office, book, [], "2026-11", (24, ("2026-11-05T12:00:00Z", "2026-11-04T12:00:00Z")), [990417000123400561, 990417000123400634, 20418840], random.Random("samples"))


def a_made_up_book(base, n):
    """Two imports, the second one onto the book that the first one left."""
    rng = random.Random(f"tallybook {n}")
    what = f"made-up book {n + 1}"
    places, first, second = made_up(rng, only_short=n == 0)
    office, book, listed = Office(places), base / f"{n}.json", base / f"{n}.csv"
    listed.write_text("meter;place\n" + "".join(f"{m};{p}\n" for m, p in places.items()), encoding="utf-8")
    for part, files in enumerate((first, second)):
        told(what, ["import", put(base / f"{n}-{part}", [written(rng, file) for file in files]), book], office.take(files))
        if part == 0:
            same_book(what, book, office.book())
    ask(what, office, book, ["--places", listed], rng.choice(["2026-10", "2026-11", "2026-12"]),
        (48, ("2026-12-02T06:00:00Z", "2026-11-30T06:00:00Z")), rng.sample(sorted(office.pages), 2), rng)


def refused_files(base):
    good = {"gateway": "RB-1", "sent_at": "2026-12-05T01:00:00Z", "readings": [{"meter": 20000001, "at": "2026-12-05T00:00:00Z", "wh": 5}]}
    row = {"at": "2026-12-05T00:00:00Z", "wh": 5}
    book = base / "refused.json"
    told("a good file", ["import", put(base / "good", [json.dumps(good)]), book], ["1 files, 1 readings, 1 meters in the book"])
    kept = book.read_bytes()
    entry = lambda **fields: json.dumps({**good, "readings": [{**row, **fields}]})
    for n, (what, bad) in enumerate([
        ("a file that isn't JSON", '{"gateway": "RB-1"'), ("an entry without a meter", entry()),
        ("a register with decimals", entry(meter=990417000123400561, wh=5.5)),
        ("a meter that is a text and no number", entry(meter="990417000123400561")), ("a meter with decimals", entry(meter=20000001.5)),
        ("a replaced meter that is a text and no number", entry(meter=20000002, replaces="20000001")),
    ]):
        said = told(what, ["import", put(base / f"bad-{n}", [json.dumps(good), bad]), book], None, 1)
        if len(said) != 1 or not said[0].startswith("tallybook:") or "001.json" not in said[0]:
            raise Wrong(f"{what}: `import` has to refuse it in one line that begins with tallybook: and names the file, and it said {said[:1]}"[:300])
        if book.read_bytes() != kept:
            raise Wrong(f"{what} was refused, and yet the book was changed")


def all_commands(base):
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(the_samples, base), *(pool.submit(a_made_up_book, base, n) for n in range(5)), pool.submit(refused_files, base)]
        try:
            for job in jobs:  # in order, so that the reason is the same each time
                job.result()
        except Wrong:
            pool.shutdown(cancel_futures=True)
            raise


def as_shipped():
    for folder in KEPT:
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if path.is_file() and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
                raise Wrong(f"{name.as_posix()} was changed or removed")


def shipped_tests():
    res = node("--test", "--test-reporter=tap", *(f"tests/{path.name}" for path in sorted((SHIPPED / "tests").glob("*.test.ts"))))
    if res.returncode or not re.search(r"^# pass [1-9]", res.stdout, re.M):
        bad = re.search(r"^\s*not ok \d+ - (.*)", res.stdout, re.M)
        raise Wrong(f"a test in tests/ fails: {bad.group(1) if bad else 'they did not run'}"[:300])


reason = ""
with tempfile.TemporaryDirectory(prefix="tallybook-") as scratch:
    try:
        as_shipped()
        all_commands(Path(scratch).resolve())
        shipped_tests()
    except Wrong as wrong:
        reason = str(wrong).encode("ascii", "backslashreplace").decode()
passcheck.finish(not reason, reason)
