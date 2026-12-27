"""Pass when the shipped tests still pass, docs/ and data/ are as they were, and each command of `python3 -m daybook` puts
each order in the trading day that docs/trading-day.md gives it, on data folders made here: 107 branches in 17 zones, around
the days on which their clocks or their start times change, with orders on both sides of each start.

The key is `start` below. It looks at the branch's clock minute by minute, where the answers have their own ways."""
import csv
import datetime as dt
import importlib.util
import io
import json
import random
import re
import resource
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
LONGEST = 240  # seconds for all commands, on a machine that may be busy. drive.py stops one that uses 20 seconds of CPU time.
UTC = dt.timezone.utc
DAY, MINUTE, SECOND = dt.timedelta(days=1), dt.timedelta(minutes=1), dt.timedelta(seconds=1)
VAT = {"AA": [("2019-01-01", 700)], "BB": [("2019-01-01", 1900), ("2026-03-29", 1300), ("2026-10-25", 500)],
       "CC": [("2019-01-01", 860), ("2026-03-08", 888), ("2026-04-05", 1000), ("2026-11-01", 1050)]}

# Season -> (zone, the date on which its clock changes, a start time that the change skips or repeats, a zone that
# tills could be set to).
CHANGES = {
    "spring": [("Europe/Lisbon", "2026-03-29", "01:30", "Europe/Berlin"), ("Atlantic/Azores", "2026-03-29", "00:30", "Europe/Lisbon"),
               ("Europe/Berlin", "2026-03-29", "02:17", "UTC"), ("Asia/Beirut", "2026-03-29", "00:15", "Europe/Athens"),
               ("America/New_York", "2026-03-08", "02:30", "America/Chicago"), ("America/Havana", "2026-03-08", "00:45", "America/New_York")],
    "southern-autumn": [("America/Santiago", "2026-04-05", "00:00", "America/New_York"), ("Australia/Adelaide", "2026-04-05", "02:15", "Australia/Sydney"),
                        ("Australia/Lord_Howe", "2026-04-05", "01:45", "Australia/Sydney"), ("Pacific/Auckland", "2026-04-05", "02:30", "Australia/Sydney"),
                        ("Pacific/Chatham", "2026-04-05", "03:00", "Pacific/Auckland")],
    "southern-spring": [("America/Santiago", "2026-09-06", "00:20", "UTC"), ("Pacific/Auckland", "2026-09-27", "02:45", "Pacific/Chatham"),
                        ("Australia/Adelaide", "2026-10-04", "02:30", "Australia/Brisbane"),
                        ("Pacific/Chatham", "2026-09-27", "03:00", "Pacific/Auckland")],
    "autumn": [("Europe/Lisbon", "2026-10-25", "01:15", "Atlantic/Azores"), ("Atlantic/Azores", "2026-10-25", "00:30", "Europe/Berlin"),
               ("Europe/Berlin", "2026-10-25", "02:00", "Europe/Lisbon"), ("Asia/Beirut", "2026-10-25", "00:00", "Europe/Berlin"),
               ("America/New_York", "2026-11-01", "01:43", "America/Halifax"), ("America/Havana", "2026-11-01", "00:30", "UTC")],
    # Clocks that nobody changes. Here the date is that of a new start time.
    "steady": [("Asia/Kathmandu", "2026-05-11", "00:00", "Asia/Kolkata"), ("Asia/Kolkata", "2026-05-11", "04:00", "Asia/Kathmandu"),
               ("America/Phoenix", "2026-05-11", "00:00", "UTC"), ("Pacific/Honolulu", "2026-05-11", "03:33", "America/Phoenix"),
               ("Asia/Tokyo", "2026-05-11", "05:00", "Pacific/Auckland"), ("Pacific/Kiritimati", "2026-05-11", "01:00", "Asia/Tokyo")],
}


def date(text):
    return dt.date.fromisoformat(text)


def stamp(moment):
    return f"{moment:%Y-%m-%dT%H:%M:%SZ}"


class Branch:
    def __init__(self, name, country, zone, till_zone, opened, starts):
        self.id, self.country, self.zone, self.opened, self.starts = name, country, ZoneInfo(zone), opened, starts
        self.till_zone = ZoneInfo(till_zone or zone)
        self.row = {"id": name, "name": f"Quillbrook {name}", "country": country, "currency": "XTS", "zone": zone,
                    "opened": str(opened), "day_starts": [{"from": str(d), "at": at} for d, at in starts]}
        if till_zone:
            self.row["till_zone"] = till_zone
        self.known, self.orders = {}, []

    def clock(self, moment):
        return moment.astimezone(self.zone).replace(tzinfo=None)

    def start(self, day):
        """The first moment at which the clock shows this date and its start time, or a later time."""
        if day not in self.known:
            at = [at for since, at in self.starts if since <= day][-1]
            shown = dt.datetime.combine(day, dt.time.fromisoformat(at))
            guess = shown.replace(tzinfo=UTC)
            offsets = [(guess + n * dt.timedelta(hours=30)).astimezone(self.zone).utcoffset() for n in (-1, 1)]
            moment, last = guess - max(offsets), guess - min(offsets)
            while self.clock(moment) < shown:
                moment += MINUTE
            assert moment <= last and self.clock(moment - MINUTE) < shown, (self.id, day)
            self.known[day] = moment
        return self.known[day]

    def day(self, moment):
        day = moment.date() + 2 * DAY
        while day >= self.opened and self.start(day) > moment:
            day -= DAY
        return day

    def rate(self, day):
        return [bps for since, bps in VAT[self.country] if date(since) <= day][-1]

    def vat(self, order):
        bps = self.rate(order["day"])
        cents = int(Fraction(order["total"] * bps, 10000 + bps) + Fraction(1, 2))
        return cents if order["kind"] == "sale" else -cents


def make(folder, name, places):
    """The branches of a folder, with its files written."""
    r = random.Random(f"daybook {name}")
    made = []
    for zone, when, inside, other in places:
        when = date(when)
        town = zone.split("/")[-1].lower().replace("_", "-")
        early = date("2025-01-10")
        late = when - 2 * DAY if name.startswith("steady") else early
        plans = [("midnight", None, early, [(early, "00:00")]), ("inside", None, early, [(early, inside)]),
                 ("later", other, early, [(early, "00:00"), (when, "05:00")]),
                 ("sooner", None, late, [(late, "06:30"), (when + DAY, "00:30" if inside == "00:00" else inside)])]
        for plan, tills, opened, starts in plans if zone != "America/Phoenix" else plans[:3]:
            branch = Branch(f"{town}-{plan}", r.choice(sorted(VAT)), zone, tills, opened, starts)
            branch.event = when
            made.append(branch)
    web, logs, serial = {}, {}, r.randrange(29 ** 4)
    for branch in made:
        number = {till: r.randrange(1000, 8000) for till in (1, 2, 3)}
        moments = set()
        for day in [branch.event + n * DAY for n in range(-3, 5)]:
            if day < branch.opened:
                continue
            start = branch.start(day)
            near = abs(day - branch.event) <= DAY
            for gap in (0, 1, r.randrange(60, 900), r.randrange(900, 1800), r.randrange(1800, 3600), r.randrange(3600, 7200)) if near \
                    else (0, 1, r.randrange(60, 7200)):
                moments |= {start + gap * SECOND} | ({start - max(gap, 1) * SECOND} if day > branch.opened else set())
            moments |= {start + r.randrange(7200, 72000) * SECOND for _ in range(2 if near else 1)}
        if branch.event == date("2026-05-11") or not branch.id.endswith("midnight"):
            sides = {m: r.choice("wt") for m in moments}
        else:
            sides = {m: "wt" if r.random() < 0.3 else r.choice("wt") for m in moments}
        for moment in sorted(moments):
            for side in sides[moment]:
                order = {"placed_at": moment, "kind": "refund" if r.random() < 0.12 else "sale", "total": r.randrange(200, 9000),
                         "day": branch.day(moment)}
                if side == "w":
                    serial += r.randrange(1, 40)
                    order.update(source="web", order=f"W-{serial:06d}")
                    web.setdefault(moment.date(), []).append((moment, f"{order['order']},{branch.id},{stamp(moment)},{order['kind']},{order['total']}\n"))
                else:
                    till, shown = r.choice((1, 2, 3)), moment.astimezone(branch.till_zone)
                    number[till] += 1
                    order.update(source="till", order=f"T{till}-{number[till]:06d}")
                    logs.setdefault((branch.id, shown.date()), []).append(
                        (moment + r.choice((1, 2, 3, 50)) * SECOND,
                         f"{shown:%H:%M:%S}{'b' if shown.fold else ''} {order['order']} {order['kind']} {order['total']}\n"))
                branch.orders.append(order)
        # This clock is put back by half an hour, not by an hour. The draw has no till order in its second run, so here is one.
        if branch.zone.key == "Australia/Lord_Howe" == branch.till_zone.key:
            moment = dt.datetime(2026, 4, 4, 15, 22, 41, tzinfo=UTC)
            branch.orders.append({"placed_at": moment, "kind": "sale", "total": 2000, "day": branch.day(moment), "source": "till", "order": "T4-000001"})
            logs.setdefault((branch.id, date("2026-04-05")), []).append((moment + SECOND, "01:52:41b T4-000001 sale 2000\n"))
        branch.orders.sort(key=lambda o: (o["placed_at"], o["order"]))
    (folder / "web").mkdir(parents=True)
    (folder / "branches.json").write_text(json.dumps([b.row for b in made], indent=1), encoding="utf-8")
    (folder / "vat.json").write_text(json.dumps({c: [{"from": d, "bps": bps} for d, bps in steps] for c, steps in VAT.items()}))
    for day, lines in web.items():
        (folder / "web" / f"{day}.csv").write_text("order,branch,placed_at,kind,total\n" + "".join(t for _, t in sorted(lines)))
    for (branch, day), lines in logs.items():
        path = folder / "tills" / branch / f"{day}.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(t for _, t in sorted(lines)))
    return made


# What each command should print, from the orders and their days.


def count(some):
    return {"sales": sum(o["kind"] == "sale" for o in some), "refunds": sum(o["kind"] == "refund" for o in some),
            "gross": sum(o["total"] if o["kind"] == "sale" else -o["total"] for o in some)}


def plain(order):
    return {"order": order["order"], "source": order["source"], "placed_at": stamp(order["placed_at"]), "kind": order["kind"],
            "total": order["total"]}


def daily(branch, day):
    some = [o for o in branch.orders if o["day"] == day]
    return {"branch": branch.id, "date": str(day), "currency": "XTS", "starts": stamp(branch.start(day)),
            "ends": stamp(branch.start(day + DAY)), "orders": [plain(o) for o in some], **count(some),
            "vat": sum(branch.vat(o) for o in some)}


def week(branch, first):
    days = [first + n * DAY for n in range(7)]
    lines = [{"date": str(day), **count([o for o in branch.orders if o["day"] == day])} for day in days]
    return {"branch": branch.id, "days": lines, "gross": sum(line["gross"] for line in lines)}


def month(branch, first):
    some = [o for o in branch.orders if (o["day"].year, o["day"].month) == (first.year, first.month)]
    rates = {}
    for order in some:
        line = rates.setdefault(branch.rate(order["day"]), [0, 0])
        line[0] += order["total"] if order["kind"] == "sale" else -order["total"]
        line[1] += branch.vat(order)
    return {"branch": branch.id, "month": f"{first:%Y-%m}", **count(some), "vat": sum(v for _, v in rates.values()),
            "rates": [{"bps": bps, "gross": rates[bps][0], "vat": rates[bps][1]} for bps in sorted(rates)]}


def export(branch, first, last):
    return [{"date": str(o["day"]), **plain(o), "vat": branch.vat(o)} for o in branch.orders if first <= o["day"] <= last]


def due(branches, moment):
    days = {b.id: b.day(moment) - DAY for b in branches}
    return {"at": stamp(moment), "days": {b.id: str(days[b.id]) if days[b.id] >= b.opened else None for b in branches}}


def money(cents):
    return f"{'-' * (cents < 0)}{abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def table(command, made):
    """The cells that belong on one line of the table for people, for each line that has something of the report."""
    if command == "daily":
        return [[o["order"], o["kind"], money(o["total"] if o["kind"] == "sale" else -o["total"])] for o in made["orders"]] \
            + [[money(made["gross"])], [money(made["vat"])]]
    if command == "week":
        return [[d["date"], str(d["sales"]), str(d["refunds"]), money(d["gross"])] for d in made["days"]] + [[money(made["gross"])]]
    if command == "month":
        return [[money(made["gross"])]] + [[money(r["gross"]), money(r["vat"])] for r in made["rates"]]
    return [[branch] + ([day] if day else []) for branch, day in made["days"].items()]


def lines_missing(what, text, want):
    lines = [set(line.split()) for line in text.splitlines()]
    missing = [cells for cells in want if not any(set(cells) <= line for line in lines)]
    return [("table", f"{what} as a table has no line with {' and '.join(missing[0])}")] if missing else []


def compare(what, got, want):
    """(kind of problem, text) for each difference between a report and the key."""
    if isinstance(want, list):  # export
        if not isinstance(got, list) or not all(isinstance(o, dict) for o in got):
            return [("shape", f"{what} doesn't print a list of orders")]
        problems = compare_orders(what, got, want)
        have = {str(o.get("order")): o for o in got}
        for order in want:
            for key in ("date", "vat"):
                one = have.get(order["order"], order)
                if one.get(key) != order[key]:
                    name = "trading day" if key == "date" else key
                    problems.append((key, f"{what} gives {name} {one.get(key)} for order {order['order']} of {order['placed_at']}, expected {order[key]}"))
        return problems
    if not isinstance(got, dict):
        return [("shape", f"{what} doesn't print an object")]
    problems = []
    for key, value in want.items():
        if key == "orders":
            if not isinstance(got.get(key), list) or not all(isinstance(o, dict) for o in got[key]):
                problems.append(("shape", f"{what} has no list of orders"))
            else:
                problems += compare_orders(what, got[key], value)
        elif got.get(key) != value:
            if key == "days":
                pairs = [(line["date"], line, one) for line, one in zip(value, got[key])] if isinstance(value, list) and isinstance(got.get(key), list) \
                    else [(b, d, (got.get(key) or {}).get(b)) for b, d in value.items()] if isinstance(value, dict) and isinstance(got.get(key), dict) else []
                pairs = [(name, a, b) for name, a, b in pairs if a != b]
                text = f"{pairs[0][0]} is {pairs[0][2]}, expected {pairs[0][1]}" if pairs else f"has other days than expected"
                problems.append((key, f"{what}: {text}"))
            else:
                problems.append((key, f"{what}: {key} is {str(got.get(key))[:200]}, expected {str(value)[:200]}"))
    return problems


def compare_orders(what, got, want):
    have, need = {str(o.get("order")): o for o in got}, {o["order"]: o for o in want}
    problems = []
    missing, extra = [o for o in want if o["order"] not in have], [o for o in got if str(o.get("order")) not in need]
    if missing:
        problems.append((f"misses {missing[0]['source']}", f"{what} misses {len(missing)} orders, such as {missing[0]['source']} order {missing[0]['order']} of {missing[0]['placed_at']}"))
    if extra:
        problems.append(("extra", f"{what} has {len(extra)} orders of other days, such as {extra[0].get('source')} order {extra[0].get('order')}"))
    for name in need:
        if name in have and {k: have[name].get(k) for k in ("source", "placed_at", "kind", "total")} != {k: need[name][k] for k in ("source", "placed_at", "kind", "total")}:
            problems.append(("changed", f"{what} has {need[name]['source']} order {name} at {have[name].get('placed_at')}, expected {need[name]['placed_at']}"))
            break
    if not problems and [o.get("order") for o in got] != [o["order"] for o in want]:
        problems.append(("order", f"{what} doesn't have its orders by time and number, or has one twice"))
    return problems


def commands(branches):
    """(argv, the function that reads its output, what it should be) for a folder."""
    out = [(["check", "--json"], json.loads, [])]
    for n, b in enumerate(branches):
        days = [d for d in (b.event + k * DAY for k in range(-2, 3)) if d >= b.opened]
        out += [(["daily", b.id, str(day), "--json"], json.loads, daily(b, day)) for day in days[1:4]]
        if b.id.endswith(("inside", "sooner")):
            out.append((["week", b.id, str(days[0]), "--json"], json.loads, week(b, days[0])))
        out.append((["export", b.id, str(days[0]), str(days[-1]), "--json"], json.loads, export(b, days[0], days[-1])))
        # The months on both sides of an edge that has orders near it, where the day doesn't start at midnight.
        for edge in [d for d in (b.event + k * DAY for k in range(-3, 5)) if d.day == 1 and b.id.endswith(("inside", "later"))]:
            for first in [(edge - DAY).replace(day=1), edge][:2 if b.id.endswith("inside") else 1]:
                out.append((["month", b.id, f"{first:%Y-%m}", "--json"], json.loads, month(b, first)))
        if n % 5 == 0:
            out.append((["month", b.id, f"{b.event:%Y-%m}", "--json"], json.loads, month(b, b.event.replace(day=1))))
        if (n + len(branches)) % 9 == 0:
            rows = [{k: str(v) for k, v in row.items()} for row in export(b, days[0], days[1])]
            out.append((["export", b.id, str(days[0]), str(days[1])], lambda text: list(csv.DictReader(io.StringIO(text))), rows))
            out.append((["daily", b.id, str(days[1])], str, table("daily", daily(b, days[1]))))
            out.append((["week", b.id, str(days[1])], str, table("week", week(b, days[1]))))
            out.append((["month", b.id, f"{b.event:%Y-%m}"], str, table("month", month(b, b.event.replace(day=1)))))
    moments = {b.start(b.event + k * DAY) + gap * SECOND for b in branches for k in (0, 1) for gap in (-1, 0)}
    out += [(["due", "--at", stamp(m), "--json"], json.loads, due(branches, m)) for m in sorted(moments)[::3]]
    out.append((["due", "--at", stamp(min(moments))], str, table("due", due(branches, min(moments)))))
    return out


def files_changed():
    """The first file of docs/ or data/ that isn't as it was, or an empty string."""
    for path in sorted(p for folder in ("docs", "data") for p in (HERE / "repo" / folder).rglob("*") if p.is_file()):
        name = path.relative_to(HERE / "repo").as_posix()
        try:
            if (WORK / name).read_bytes() != path.read_bytes():
                return f"{name} was changed"
        except OSError:
            return f"{name} is gone"
    return ""


def shipped_tests():
    """What is wrong with the shipped tests on this work, or an empty string."""
    for path in sorted((HERE / "repo/tests").glob("*.py")):
        try:
            if (WORK / "tests" / path.name).read_bytes() != path.read_bytes():
                return f"tests/{path.name} was changed"
        except OSError:
            return f"tests/{path.name} is gone"
    names = [f"tests.{p.stem}" for p in sorted((HERE / "repo/tests").glob("test_*.py"))]
    run = "import sys, unittest; sys.path.append(sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", run, str(WORK), *names], cwd=str(WORK), capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    failed = re.findall(r"^(?:FAIL|ERROR): (.*)$", res.stderr, re.M)
    return f"shipped tests fail: {', '.join(failed[:3])}"[:300]


def starved():
    """Whether what ran for LONGEST seconds has hardly computed. Then the machine was too busy, which says nothing of the work."""
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return used.ru_utime + used.ru_stime < 60


def verdict():
    problem = files_changed() or shipped_tests()
    if problem:
        return problem
    with tempfile.TemporaryDirectory() as tmp:
        jobs, plans = [], []
        # A few zones to a folder, since each command reads the web orders of all its branches.
        for name, places in [(f"{season}-{n}", some[n:n + 2]) for season, some in CHANGES.items() for n in range(0, len(some), 2)]:
            folder = Path(tmp).resolve() / name
            plan = commands(make(folder, name, places))
            jobs.append([str(folder), [argv for argv, _, _ in plan]])
            plans.append(plan)
        began, answers = time.monotonic(), [None] * len(jobs)
        # Four folders at a time, for the sake of a slow answer on a busy machine.
        with ThreadPoolExecutor(4) as pool:
            for n, part in enumerate(pool.map(lambda n: passcheck.probe(WORK, HERE / "drive.py", jobs[n::4], timeout=LONGEST), range(4))):
                if not isinstance(part, list) or [len(some) for some in part] != [len(plan) for plan in plans[n::4]]:
                    late = time.monotonic() - began >= LONGEST
                    if late and starved():
                        raise RuntimeError("no grade: this machine is too busy")
                    return f"the commands of daybook take over {LONGEST} seconds" if late else "the commands of daybook can't be run"
                answers[n::4] = part
    problems = {}
    for (argv, read, want), (code, out, err) in zip(sum(plans, []), sum(answers, [])):
        what = " ".join(argv).replace(" --json", "")
        if code != 0:
            problems.setdefault("exit", f"{what} exits with {code}: {err}")
            continue
        if read is str:
            for kind, text in lines_missing(what, out, want):
                problems.setdefault((argv[0], kind), text)
            continue
        try:
            got = read(out)
        except ValueError:
            problems.setdefault("json", f"{what} doesn't print JSON")
            continue
        for kind, text in compare(what, got, want):
            problems.setdefault((argv[0], kind), text)
    return "; ".join(list(problems.values())[:8]) + (f"; and {len(problems) - 8} more kinds" if len(problems) > 8 else "")


reason = verdict()
passcheck.finish(not reason, reason)
