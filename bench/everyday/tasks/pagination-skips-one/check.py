"""Pass when every list of the work's API, read page by page, gives what docs/lists.md says, whatever the sort, the filters, the sizes, the
data and the changes between two pages, also from a token or a database that the shipped version made; when the calendar and the screen in
the shed get whole lists again; and when docs/, data/ and tests/ are as they were shipped and those tests pass.

drive.py reads the pages. The model below has the lists, their order and their pages from docs/lists.md, without SQL."""
import base64
import importlib.util
import json
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from functools import cmp_to_key, lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
COLUMNS = {
    "customers": ["number", "name", "town", "phone", "berth"],
    "jobs": ["number", "customer", "boat", "work", "status", "opened", "due", "finished", "quarters"],
    "parts": ["number", "name", "supplier", "shelf", "stock", "minimum", "price"],
    "invoices": ["number", "job", "issued", "total", "paid"],
}
SORTS = {
    "jobs": ["number", "opened", "due", "boat", "customer"],
    "parts": ["number", "name", "shelf", "stock", "price"],
    "customers": ["number", "name", "town"],
    "invoices": ["number", "issued", "total", "paid", "customer"],
}
FIRST = {"jobs": "number", "parts": "name", "customers": "name", "invoices": "number"}


# The model.

class Yard:
    def __init__(self, tables):
        self.rows = {table: {row[0]: dict(zip(columns, row)) for row in tables.get(table, [])} for table, columns in COLUMNS.items()}

    def change(self, table, number, values):
        if values is None:
            del self.rows[table][number]
        elif isinstance(values, list):
            self.rows[table][number] = dict(zip(COLUMNS[table], values))
        else:
            self.rows[table][number].update(values)

    def entries(self, name, filters):
        """The entries of a list as the API shows them, in no order."""
        out = []
        for row in self.rows[name].values():
            if name == "jobs":
                shown = {**{key: row[key] for key in ("number", "boat", "work", "status", "opened", "due")},
                         "customer": self.rows["customers"][row["customer"]]["name"], "hours": row["quarters"] / 4}
                fits = {"status": lambda v: row["status"] == v, "customer": lambda v: row["customer"] == int(v),
                        "due_before": lambda v: row["due"] is not None and row["due"] < v}
            elif name == "parts":
                shown = dict(row)
                fits = {"supplier": lambda v: row["supplier"] == v, "short": lambda v: (row["stock"] < row["minimum"]) == bool(int(v))}
            elif name == "customers":
                shown = dict(row)
                fits = {"town": lambda v: row["town"] == v}
            else:
                customer = self.rows["jobs"][row["job"]]["customer"]
                shown = {**row, "customer": self.rows["customers"][customer]["name"]}
                fits = {"customer": lambda v: customer == int(v), "open": lambda v: (row["paid"] is None) == bool(int(v))}
            if all(fits[key](value) for key, value in filters.items()):
                out.append(shown)
        return out


@lru_cache(maxsize=None)
def plain(value):
    """Text as the order sees it: A to Z are a to z, and the rest goes by its place in Unicode."""
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in value) if isinstance(value, str) else value


def compare(sort, one, other):
    """Below 0 if the place `one`, a value and a number, comes before `other`."""
    (a, m), (b, n) = one, other
    if a is None or b is None:
        by_value = (a is None) - (b is None)
    else:
        by_value = (plain(a) > plain(b)) - (plain(a) < plain(b))
        by_value = -by_value if sort.startswith("-") else by_value
    return by_value or (m > n) - (m < n)


def places(yard, name, filters, sort):
    """(place, entry) of the whole list in its order."""
    field = sort.lstrip("-")
    found = [((entry[field], entry["number"]), entry) for entry in yard.entries(name, filters)]
    return sorted(found, key=cmp_to_key(lambda a, b: compare(sort, a[0], b[0])))


def pages_of(tables, walk, place):
    """The pages that a walk has to get, from its first one or from a place on."""
    yard, out = Yard(tables), []
    filters = {key: value for key, value in walk["params"].items() if key != "sort"}
    sort = walk["params"].get("sort", FIRST[walk["list"]])
    whole = places(yard, walk["list"], filters, sort)
    for n in range(walk["most"]):
        size = walk["sizes"][n % len(walk["sizes"])]
        ahead = [each for each in whole if place is None or compare(sort, each[0], place) > 0]
        more = len(ahead) > size
        out.append({"entries": [entry for _, entry in ahead[:size]], "total": len(whole), "more": more})
        if not more:
            break
        place = ahead[size - 1][0]
        changes = walk["changes"].get(str(n + 1), [])
        for change in changes:
            yard.change(*change)
        whole = places(yard, walk["list"], filters, sort) if changes else whole
    return out


# The lists to read.

NAMES = ["Mora Haldane", "mora haldane", "van Harlow", "Van Harlow", "de Ruyck", "DE RUYCK", "Zandt", "Åsa Brink", "åsa brink", "Øyvind", "Tern", "tern",
         "TERN", "tern 2", "Tern_2", "Tern-2", "[Tern]", "2 Terns", "a", "B", "b", "C"]
DAYS = ["2026-09-30", "2026-10-01", "2026-10-02", "2026-11-30", "2026-12-01"]


def some_yard(rng):
    """A small yard with many equal values and many that are missing."""
    names = rng.sample(NAMES, rng.randrange(2, 10))
    days = rng.sample(DAYS, rng.randrange(1, 5))
    missing = rng.choice([0, 0.15, 0.4, 0.9])

    def maybe(value):
        return None if rng.random() < missing else value

    def numbers(most):
        return sorted(rng.sample(range(1, 80), rng.randrange(1, most)))

    customers = [[n, rng.choice(names), maybe(rng.choice(names)), None, maybe("B4")] for n in numbers(16)]
    jobs = [new_job(rng, n, customers, names, days, maybe) for n in numbers(26)]
    parts = [[n, rng.choice(names), rng.choice(["Lund Bronze", "Oostzee"]), maybe(rng.choice(["A-1", "a-1", "B-2", "b-10", "f-3"])), rng.randrange(5),
              rng.randrange(4), maybe(rng.choice([0, 95, 1250, 1250, 40000]))] for n in numbers(26)]
    invoices = [[n, rng.choice(jobs)[0], rng.choice(days), rng.choice([-1500, 0, 1500, 1500, 90000]), maybe(rng.choice(days))] for n in numbers(26)]
    for table in (jobs, customers, parts, invoices):
        rng.shuffle(table)
    return {"customers": customers, "jobs": jobs, "parts": parts, "used_parts": [], "invoices": invoices}


def new_job(rng, number, customers, names, days, maybe):
    minute = rng.choice(days) + rng.choice(["T08:10", "T08:10", "T14:45"])
    return [number, rng.choice(customers)[0], rng.choice(names), "polish hull", rng.choice(["open", "waiting", "done"]), minute, maybe(rng.choice(days)), None,
            rng.randrange(20)]


def some_filters(rng, name):
    if rng.random() < 0.6:
        return {}
    return {"jobs": lambda: rng.choice([{"status": "open"}, {"due_before": "2026-11-30"}, {"status": "waiting", "due_before": "2026-12-02"}]),
            "parts": lambda: rng.choice([{"short": "0"}, {"short": "1"}, {"supplier": "Oostzee"}]),
            "customers": lambda: {"town": "tern"}, "invoices": lambda: rng.choice([{"open": "1"}, {"open": "0"}])}[name]()


def some_changes(rng, tables, name):
    """Entries that go, come or get another value, after most of the pages."""
    here, out = {row[0]: row for row in tables[name]}, {}
    names, days = NAMES, DAYS
    maybe = lambda value: rng.choice([value, value, None])  # noqa: E731
    for n in range(1, 12):
        out[str(n)] = []
        for _ in range(rng.randrange(4)):
            what = rng.random()
            if what < 0.4 and here and name in ("parts", "invoices"):
                out[str(n)].append([name, here.pop(rng.choice(sorted(here)))[0], None])
            elif what < 0.7:
                number = rng.choice([k for k in range(1, 99) if k not in here])
                here[number] = {
                    "customers": lambda: [number, rng.choice(names), maybe(rng.choice(names)), None, None],
                    "jobs": lambda: new_job(rng, number, tables["customers"], names, days, maybe),
                    "parts": lambda: [number, rng.choice(names), "Oostzee", maybe("A-1"), rng.randrange(5), 2, maybe(1250)],
                    "invoices": lambda: [number, tables["jobs"][0][0], rng.choice(days), rng.choice([-1500, 1500]), maybe(rng.choice(days))],
                }[name]()
                out[str(n)].append([name, number, here[number]])
            elif here:
                number = rng.choice(sorted(here))
                out[str(n)].append([name, number, {
                    "customers": lambda: {"name": rng.choice(names), "town": maybe(rng.choice(names))},
                    "jobs": lambda: {"due": maybe(rng.choice(days)), "status": "open", "boat": rng.choice(names)},
                    "parts": lambda: {"price": maybe(95), "stock": rng.randrange(5)},
                    "invoices": lambda: {"paid": maybe(rng.choice(days))},
                }[name]()])
    return out


def shipped_token(name, sort, place):
    """The token that Slipway 1.8.2 makes for a place."""
    text = json.dumps([name, sort, *place], ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


def cases():
    """(tables, [(what, walk, the place it begins at)]) for each yard."""
    def walk(name, params, sizes, changes=None, after=None):
        return {"list": name, "params": params, "sizes": sizes, "changes": changes or {}, "after": after, "most": 60}

    yard = json.loads((SHIPPED / "data" / "yard.json").read_text(encoding="utf-8"))
    every = [(name, sign + sort) for name, sorts in SORTS.items() for sort in sorts for sign in ("", "-")]
    first = [(f"{name}?sort={sort}&size={size} of data/yard.json", walk(name, {"sort": sort}, [size]), None) for name, sort in every for size in (20, 7, 50)]
    first += [(f"{name} of data/yard.json without a sort", walk(name, {}, [9, 200]), None) for name in SORTS]
    out = [(yard, first)]
    for seed in range(22):
        rng = random.Random(f"pages {seed}")
        tables, walks = some_yard(rng), []
        for name, sort in every:
            if rng.random() < 0.5:
                filters = some_filters(rng, name)
                walks.append((f"{name}?sort={sort} with {filters or 'no filter'}, made-up yard {seed + 1}",
                              walk(name, {"sort": sort, **filters}, rng.choice([[1], [2], [3], [4, 1, 2], [5], [7]])), None))
            if rng.random() < 0.3:
                walks.append((f"{name}?sort={sort} with changes between the pages, made-up yard {seed + 1}",
                              walk(name, {"sort": sort}, rng.choice([[1], [2], [3], [2, 5]]), some_changes(rng, tables, name)), None))
            if rng.random() < 0.3:
                place = rng.choice(places(Yard(tables), name, {}, sort))[0]
                if rng.random() < 0.3:  # an entry that is gone
                    number = rng.randrange(1, 80)
                    place = (number if sort.lstrip("-") == "number" else place[0], number)
                walks.append((f"{name}?sort={sort} from a token of 1.8.2, made-up yard {seed + 1}",
                              walk(name, {"sort": sort}, [rng.randrange(1, 6)], after=shipped_token(name, sort, place)), place))
        out.append((tables, walks))
    return out


def old_database(path, tables):
    """A file as Slipway 1.8.2 left it. A new version goes on with it, and its CREATE TABLE IF NOT EXISTS changes nothing there."""
    db = sqlite3.connect(str(path))
    db.executescript((SHIPPED / "slipway" / "schema.sql").read_text(encoding="utf-8"))
    for table, rows in tables.items():
        for row in rows:
            db.execute(f"INSERT INTO {table} VALUES ({', '.join('?' * len(row))})", row)
    db.commit()
    db.close()


def refusals():
    """Walks that begin with a token that isn't good for them."""
    good = shipped_token("jobs", "due", ["2026-11-30", 3])
    return [{"list": name, "params": {"sort": sort}, "sizes": [5], "changes": {}, "after": token, "most": 1}
            for name, sort, token in (("jobs", "-due", good), ("invoices", "paid", good), ("jobs", "due", "none"), ("jobs", "due", good[3:]), ("jobs", "due", "W10"))]


def numbers(page):
    return [entry.get("number") for entry in page["entries"]]


def judge(got, want):
    """What is wrong with the pages of a walk, or nothing."""
    seen = []
    for n, page in enumerate(want, 1):
        if n > len(got):
            return f"page {n} is missing, {len(seen)} of {page['total']} entries came"
        mine = got[n - 1]
        if isinstance(mine, list):
            return f"page {n} ends with {mine[0]} {mine[1]}"
        if mine["fields"] != ["entries", "next", "total"]:
            return f"page {n} has the fields {mine['fields']}"
        if numbers(mine) != numbers(page):
            return f"page {n} has {numbers(mine)[:12]}, expected {numbers(page)[:12]}"
        if mine["entries"] != page["entries"]:
            return f"page {n} has other fields in its entries: {passcheck.differs(mine['entries'], page['entries'])}"
        if mine["total"] != page["total"]:
            return f"page {n} has a total of {mine['total']}, expected {page['total']}"
        if mine["more"] != page["more"]:
            return f"page {n} has {'a' if mine['more'] else 'no'} next page"
        seen += numbers(mine)
    return "" if len(got) == len(want) else f"there are {len(got)} pages, expected {len(want)}"


def check_lists():
    yards = cases()
    none = refusals()
    scripts, walks = yards[0]
    old = [(f"{what}, in a database of 1.8.2", walk, place) for what, walk, place in walks if walk["sizes"] == [20]]
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "slipway.db"
        old_database(file, scripts)
        given = {"yards": [{"tables": tables, "walks": [walk for _, walk, _ in walks]} for tables, walks in yards]
                 + [{"file": str(file), "walks": [walk for _, walk, _ in old]}, {"tables": yards[1][0], "walks": none}], "scripts": scripts}
        got = passcheck.probe(WORK, HERE / "drive.py", given)
    yards.append((scripts, old))
    if not isinstance(got, dict):
        return "the API doesn't start, or a request ends it"
    pages, wrong = iter(got["walks"]), []
    for tables, walks in yards:
        for what, walk, place in walks:
            reason = judge(next(pages), pages_of(tables, walk, place))
            if reason:
                wrong.append(f"{what}: {reason}")
    for walk, answer in zip(none, pages):
        if answer != [[400, "bad_token"]]:
            wrong.append(f"{walk['list']}?sort={walk['params']['sort']} took a token that isn't good for it")
    if wrong:
        return "; ".join(wrong[:3]) + (f"; and {len(wrong) - 3} more" if len(wrong) > 3 else "")
    return check_scripts(Yard(scripts), *got["scripts"])


def check_scripts(yard, calendar, board):
    due = [entry for _, entry in places(yard, "jobs", {}, "due") if entry["due"] and entry["status"] != "done"]
    if re.findall(r"^UID:job-(\d+)@", calendar, re.M) != [str(entry["number"]) for entry in due]:
        return f"the calendar of the crane doesn't have every job: {calendar[:120]}"
    newest = [entry for _, entry in places(yard, "jobs", {}, "-opened") if entry["status"] != "done"]
    if re.findall(r"^ *(\d+)  ", board, re.M) != [str(entry["number"]) for entry in newest]:
        return f"the screen in the shed doesn't have every job: {board[:120]}"
    return ""


def check_left_alone():
    for folder in ("docs", "data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if path.is_file() and "__pycache__" not in name.parts:
                there = WORK / name
                if not there.is_file() or there.read_bytes().replace(b"\r\n", b"\n") != path.read_bytes():
                    return f"{name.as_posix()} isn't as it was shipped"
    return ""


START_TESTS = """
import sys, unittest
sys.dont_write_bytecode = True
sys.path[:0] = [sys.argv[1]]
unittest.main(module=None, argv=["unittest", "discover", "-s", sys.argv[1] + "/tests", "-t", sys.argv[1]])
"""


def check_tests():
    """The shipped tests on the work's package."""
    with tempfile.TemporaryDirectory() as folder:
        copy, skip = Path(folder) / "copy", shutil.ignore_patterns("__pycache__")
        shutil.copytree(SHIPPED, copy, ignore=skip)
        shutil.rmtree(copy / "slipway")
        shutil.copytree(WORK / "slipway", copy / "slipway", ignore=skip)
        try:
            res = subprocess.run([sys.executable, "-I", "-c", START_TESTS, str(copy)], cwd=copy, capture_output=True, text=True, errors="replace", timeout=60)
        except subprocess.TimeoutExpired:
            return "the shipped tests don't end"
    if res.returncode != 0 or not re.search(r"^Ran [1-9]\d* tests", res.stderr, re.M):
        failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
        return f"shipped tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def main():
    reason = check_left_alone() or check_lists() or check_tests()
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


if __name__ == "__main__":
    main()
