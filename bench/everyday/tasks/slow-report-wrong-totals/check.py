"""Pass when the month report holds what docs/month-report.md says, in no more calls to the store than it allows, for
every store made up here, for the copy in data/ through the command line, and when the shipped tests still pass and
docs/, data/ and tests/ hold what was shipped.

probe.py builds the reports with the work's code. model() below works out the same report from the rows, charge by
charge, as the page describes it. No report of the model reaches the work's process."""
import csv
import datetime
import functools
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
MOST_CALLS = 60
OPEN = "9999-12-31"
INDEXES = {"customers": ["payer"], "stays": ["arrived", "left", "customer", "lot"], "moves": ["day", "customer"],
           "jobs": ["day", "customer"], "services": [], "rates": ["customer", "kind"], "fx": ["day", "currency"],
           "credits": ["month", "customer"], "readings": ["at"], "chambers": ["site"], "audit": ["at", "row"]}


def date(day):
    return datetime.date.fromisoformat(day)


@functools.lru_cache(maxsize=None)
def plus(day, count):
    return (date(day) + datetime.timedelta(days=count)).isoformat()


def ends(month):
    first = date(month + "-01")
    return first.isoformat(), plus((first + datetime.timedelta(days=31)).replace(day=1).isoformat(), -1)


# What the page asks for.

def rounded(top, bottom):
    """top / bottom, both whole and not negative, a half going up."""
    return (2 * top + bottom) // (2 * bottom)


def model(tables, month):
    first, last = ends(month)
    customers = {row["id"]: row for row in tables["customers"]}
    services = {row["id"]: row for row in tables["services"]}
    agreed, worth = {}, {}
    for row in tables["rates"]:
        agreed.setdefault((row["kind"], row["code"], row["customer"]), []).append((row["from"], row["pence"]))
    for row in tables["fx"]:
        worth.setdefault(row["currency"], {})[row["day"]] = int(row["rate"].replace(".", ""))

    def in_force(key, day):
        held = [step for step in agreed.get(key, []) if step[0] <= day]
        return max(held, key=lambda step: step[0])[1] if held else None

    def rate(kind, code, customer, day):
        own = in_force((kind, code, customer), day)
        return in_force((kind, code, "*"), day) if own is None else own

    def line_of(customer):
        row = customers.get(customer)
        payer = row["payer"] if row and row["payer"] else customer
        if payer not in lines:
            row = customers.get(payer) or {"name": "(removed)", "currency": "GBP"}
            lines[payer] = dict({"customer": payer, "name": row["name"], "currency": row["currency"]},
                                storage=0, handling=0, jobs=0, credits=0, total=0)
        return lines[payer]

    def converted(pence, currency, day):
        if currency == "GBP":
            return pence
        while day not in worth[currency]:
            day = plus(day, -1)
        return rounded(pence * worth[currency][day], 10000)

    def of_move(row):
        return row["pallets"] * rate("move", row["kind"], row["customer"], row["day"])

    def of_job(row):
        return max(row["quantity"] * services[row["service"]]["pence"], services[row["service"]]["minimum"])

    lines, sites = {}, {}

    def add(section, row, pence, day):
        line = line_of(row["customer"])
        line[section] += converted(pence, line["currency"], day)
        site = sites.setdefault(row["site"], {"site": row["site"], "storage": 0, "handling": 0, "jobs": 0, "total": 0})
        site[section] += pence
        site["total"] += pence

    for row in tables["stays"]:
        day, stop, pence, night = max(first, row["arrived"]), min(last, plus(row["left"], -1) if row["left"] != OPEN else last), 0, None
        while day <= stop:
            pence += rate("storage", row["class"], row["customer"], day)
            day, night = plus(day, 1), day
        if night:
            add("storage", row, pence * row["positions"], night)
    for section, value in (("handling", of_move), ("jobs", of_job)):
        for row in tables["moves" if section == "handling" else "jobs"]:
            if first <= row["day"] <= last:
                add(section, row, value(row), row["day"])
    charged = {row["id"]: (row, of_move) for row in tables["moves"]}
    charged.update((row["id"], (row, of_job)) for row in tables["jobs"])
    for row in tables["credits"]:
        if row["month"] == month:
            line, amount = line_of(row["customer"]), row["amount"]
            if row["kind"] == "share":
                source, value = charged[row["of"]]
                amount = rounded(converted(value(source), line["currency"], source["day"]) * row["percent"], 100)
            line["credits"] += amount
    for line in lines.values():
        line["total"] = line["storage"] + line["handling"] + line["jobs"] - line["credits"]
    return {"month": month, "customers": [lines[key] for key in sorted(lines)], "sites": [sites[key] for key in sorted(sites)]}


# Stores to try it on.

CLASSES, KINDS = ("chill", "frozen", "deep"), ("in", "out", "turn", "blast")
SERVICES = [("label", 11, 550), ("relabel", 17, 700), ("wrap", 345, 690), ("strap", 210, 420), ("repack", 48, 2400),
            ("sort", 29, 1900), ("photo", 150, 450), ("docs", 1850, 1850), ("wait", 1400, 2800)]


class House:
    """A store in the making. Each row gets the next ID of its table."""

    def __init__(self, seed, start="2025-03-01", end="2027-06-30", closed=()):
        self.rng = random.Random(seed)
        self.tables = {table: [] for table in INDEXES}
        self.tables["services"] = [{"id": code, "name": code.title(), "unit": "piece", "pence": pence, "minimum": low}
                                   for code, pence, low in SERVICES]
        for kind, codes in (("storage", CLASSES), ("move", KINDS)):
            for code in codes:
                self.rate(kind, code, "*", "2025-01-01", self.rng.randint(41, 79) if kind == "storage" else self.rng.randint(180, 960))
        eur, dkk, day = 11580, 86400, plus(start, -10)
        while day <= end:
            eur, dkk = eur + self.rng.randint(-45, 45), dkk + self.rng.randint(-310, 310)
            if date(day).weekday() < 5 and day not in closed:
                for currency, rate in (("EUR", eur), ("DKK", dkk)):
                    self.tables["fx"].append({"id": f"{currency}:{day}", "currency": currency, "day": day,
                                              "rate": f"{rate // 10000}.{rate % 10000:04}"})
            day = plus(day, 1)

    def add(self, table, letter, **row):
        row = {"id": f"{letter}{100000 + len(self.tables[table])}", **row}
        self.tables[table].append(row)
        return row["id"]

    def customer(self, number, currency="GBP", payer=None):
        self.tables["customers"].append({"id": f"C{number:03}", "name": f"House {number} Foods", "currency": currency,
                                         "payer": payer, "since": "2025-03-10", "town": "Harwick"})
        return f"C{number:03}"

    def rate(self, kind, code, customer, start, pence):
        self.add("rates", "R", **{"kind": kind, "code": code, "customer": customer, "from": start, "pence": pence})

    def stay(self, customer, arrived, left=OPEN, kind="frozen", positions=1, site="HAR"):
        n = len(self.tables["stays"])
        return self.add("stays", "S", **{"lot": f"Q-{n}", "customer": customer, "site": site, "class": kind,
                                         "positions": positions, "arrived": arrived, "left": left})

    def move(self, customer, day, pallets=1, kind="in", site="HAR"):
        return self.add("moves", "M", day=day, site=site, door=1, customer=customer, kind=kind, pallets=pallets, by="rk")

    def job(self, customer, day, quantity=1, service="wrap", site="HAR", note=None):
        return self.add("jobs", "J", day=day, site=site, customer=customer, service=service, quantity=quantity, note=note)

    def sum(self, customer, month, amount):
        return self.add("credits", "K", customer=customer, month=month, kind="sum", of=None, percent=None, amount=amount, reason="x")

    def share(self, customer, month, of, percent):
        return self.add("credits", "K", customer=customer, month=month, kind="share", of=of, percent=percent, amount=None, reason="x")

    def plan(self, name, *steps, others=None):
        return {"name": name, "indexes": INDEXES, "tables": self.tables, "steps": [list(step) for step in steps], "others": others}


def rate_changes():
    house = House(1)
    a, b = house.customer(1), house.customer(2)
    house.rate("storage", "frozen", "*", "2026-11-11", 83)
    house.rate("storage", "chill", a, "2026-11-20", 37)
    house.rate("move", "in", "*", "2026-11-16", 1010)
    house.rate("move", "out", b, "2026-11-04", 222)
    house.rate("move", "out", b, "2026-11-25", 233)
    for customer in (a, b):
        house.stay(customer, "2026-11-02", "2026-11-27", "frozen", 3)
        house.stay(customer, "2026-10-29", "2026-11-22", "chill", 2)
        house.stay(customer, "2026-11-18", OPEN, "chill", 5)
        for day in ("2026-11-03", "2026-11-04", "2026-11-15", "2026-11-16", "2026-11-24", "2026-11-25"):
            house.move(customer, day, 7, "in")
            house.move(customer, day, 9, "out")
    return house.plan("a rate that changes within the month", ("month", "2026-11"))


def ended_agreement():
    house = House(2)
    a, b = house.customer(1), house.customer(2)
    house.rate("storage", "frozen", a, "2026-03-01", 30)
    house.rate("storage", "frozen", a, "2026-11-12", None)
    house.rate("storage", "frozen", a, "2026-11-24", 33)
    house.rate("move", "in", b, "2026-03-01", 111)
    house.rate("move", "in", b, "2026-09-01", None)
    for customer in (a, b):
        house.stay(customer, "2026-11-01", OPEN)
        house.move(customer, "2026-11-13", 4)
        house.move(customer, "2026-11-25", 4)
    return house.plan("an agreement that ended", ("month", "2026-11"))


def removed_customers():
    house = House(3)
    for n, currency in enumerate(("GBP", "EUR", "GBP", "DKK", "EUR", "GBP", "GBP", "EUR"), 1):
        if n not in (2, 5):
            house.customer(n, currency, {3: "C002", 7: "C006", 6: "C001"}.get(n))
    house.rate("storage", "frozen", "C005", "2026-01-01", 21)
    for n in range(1, 9):
        house.stay(f"C{n:03}", "2026-11-05", "2026-11-09")
        house.move(f"C{n:03}", "2026-11-05", n)
    house.sum("C005", "2026-11", 77)
    return house.plan("a customer whose row was removed", ("month", "2026-11"))


def long_stays():
    house = House(4)
    a, b = house.customer(1), house.customer(2)
    for customer in (a, b):
        for arrived, left in (("2025-03-04", OPEN), ("2025-08-30", "2026-11-14"), ("2026-08-30", "2026-12-02"),
                              ("2026-08-31", "2026-11-02"), ("2026-06-01", "2026-11-01"), ("2026-10-31", "2026-11-01"),
                              ("2026-10-31", "2026-11-02"), ("2026-11-30", OPEN), ("2026-11-30", "2026-12-01"),
                              ("2026-11-12", "2026-11-12"), ("2026-12-01", OPEN), ("2026-04-01", "2026-05-01")):
            house.stay(customer, arrived, left, positions=house.rng.randint(1, 9))
    return house.plan("a lot that came long ago", ("month", "2026-11"), ("month", "2026-10"))


def many_pages():
    house = House(5)
    ids = [house.customer(n, ("GBP", "EUR", "DKK")[n % 3]) for n in range(1, 131)]
    long = "check the dates of each case first and call the office before anything leaves the store; " * 5
    for n in range(1200):
        house.move(ids[n % 130], f"2026-11-{1 + n % 30:02}", 1 + n % 13, KINDS[n % 4], ("HAR", "SAL", "TOL")[n % 5 % 3])
    for n in range(700):
        house.job(ids[n % 127], f"2026-11-{1 + n % 29:02}", 1 + n % 31, SERVICES[n % 9][0], note=long[:n % 440])
    for n in range(900):
        house.stay(ids[n % 129], f"2026-11-{1 + n % 28:02}", OPEN if n % 3 else "2026-12-03", CLASSES[n % 3], 1 + n % 7)
    return house.plan("more rows than one page holds", ("month", "2026-11"))


def closed_bank():
    # 1 November 2026 is a Sunday. The bank opened last on the 26th of October, and first on the 5th of November.
    house = House(6, closed={"2026-10-27", "2026-10-28", "2026-10-29", "2026-10-30", "2026-12-25", "2026-12-28", "2026-12-29", "2026-12-30"})
    a, b = house.customer(1, "EUR"), house.customer(2, "DKK")
    for customer in (a, b):
        for day in ("2026-10-31", "2026-11-01", "2026-11-02", "2026-11-07", "2026-11-08", "2026-12-26", "2026-12-30", "2027-01-01", "2027-01-02"):
            house.move(customer, day, 83, "in")
            house.job(customer, day, 71)
            if day != "2027-01-02":
                house.stay(customer, plus(day, -3), plus(day, 1), positions=90)
    steps = [("month", month) for month in ("2026-11", "2026-10", "2026-12", "2027-01")]
    return house.plan("a day on which the bank is closed", *steps)


def each_by_itself():
    house = House(7)
    a, b = house.customer(1, "EUR"), house.customer(2, "DKK")
    c = house.customer(3, payer=a)
    for n in range(160):
        customer = (a, b, c)[n % 3]
        day = f"2026-11-{2 + n % 5:02}"
        house.move(customer, day, 1 + n % 3, KINDS[n % 2])
        house.job(customer, day, 1 + n % 4, "strap")
        house.stay(customer, day, plus(day, 1 + n % 2))
    return house.plan("each charge converted by itself", ("month", "2026-11"))


def older_shares():
    house = House(8)
    a, b, c, d = house.customer(1, "EUR"), house.customer(2), house.customer(3, payer="C001"), house.customer(4, "DKK")
    house.rate("move", "in", "*", "2026-05-14", 777)
    house.rate("move", "in", a, "2026-08-01", 333)
    house.rate("move", "in", b, "2026-02-01", 555)
    house.rate("move", "in", b, "2026-10-10", None)
    house.move(a, "2026-11-04", 3)
    for n, customer in enumerate((a, b, c, d)):
        for day in ("2025-12-28", "2026-05-13", "2026-07-31", "2026-09-06", "2026-10-31", "2026-11-04"):
            house.share(customer, "2026-11", house.move(customer, day, 11 + n), 35)
            house.share(customer, "2026-11", house.job(customer, day, 9 + n, "photo"), 15 + n)
    house.share(b, "2026-10", house.job(b, "2026-08-02", 12), 100)
    house.sum(d, "2026-12", 912)
    return house.plan("a share of a charge of an earlier month", ("month", "2026-11"), ("month", "2026-12"), ("month", "2026-10"))


def payers_alone():
    house = House(12)
    for n in range(1, 76):
        customer = house.customer(n, payer=house.customer(100 + n, ("GBP", "EUR", "DKK")[n % 3]))
        house.move(customer, f"2026-11-{1 + n % 28:02}", 1 + n % 9, KINDS[n % 4])
    return house.plan("payers without a charge of their own", ("month", "2026-11"))


def credits_alone():
    """As many credits as a month can have: 130 for charges since March 2025, and 70 for customers with nothing else."""
    house = House(13)
    ids = [house.customer(n, ("GBP", "EUR", "DKK")[n % 3]) for n in range(1, 11)]
    for n in range(130):
        customer, day = ids[n % 10], plus("2025-03-05", n * 9 // 2)
        of = house.move(customer, day, 1 + n % 21, KINDS[n % 3]) if n % 2 else house.job(customer, day, 1 + n % 17, SERVICES[n % 9][0])
        house.share(customer, "2026-11", of, 5 + n % 90)
    for n in range(11, 81):
        house.sum(house.customer(n, payer=house.customer(100 + n, ("EUR", "GBP", "DKK")[n % 3])), "2026-11", 100 + 7 * n)
    house.stay(ids[1], "2026-11-03", "2026-11-08")
    return house.plan("credits without another charge in the month", ("month", "2026-11"))


def corrected():
    house = House(9)
    a, b, c = house.customer(1), house.customer(2, "EUR"), house.customer(3)
    house.rate("move", "in", a, "2026-02-01", 300)
    for customer in (a, b, c):
        house.stay(customer, "2026-11-03", "2026-11-08")
        house.move(customer, "2026-11-03", 5)
        house.job(customer, "2026-11-04", 6)
    house.share(b, "2026-11", house.move(b, "2026-10-09", 40), 50)
    tables = {table: {row["id"]: row for row in rows} for table, rows in house.tables.items()}
    steps = [("month", "2026-11")]
    own = next(row for row in house.tables["rates"] if row["customer"] == a)
    changes = [("moves", dict(house.tables["moves"][0], pallets=8)), ("rates", dict(own, pence=310)),
               ("customers", dict(house.tables["customers"][1], currency="DKK", name="House Two")),
               ("services", dict(tables["services"]["wrap"], pence=361)),
               ("customers", dict(house.tables["customers"][2], payer=a)),
               ("moves", dict(house.tables["moves"][3], pallets=44)),
               ("fx", dict(tables["fx"]["DKK:2026-11-04"], rate="8.0123")),
               ("stays", dict(house.tables["stays"][1], left="2026-11-06"))]
    for table, row in changes:
        steps += [("put", table, row), ("month", "2026-11")]
    steps += [("remove", "customers", a), ("month", "2026-11")]
    return house.plan("a report after a correction", *steps)


def two_stores():
    one, two = House(10), House(11)
    for house, currencies in ((one, ("GBP", "EUR")), (two, ("DKK", "GBP"))):
        for n, currency in enumerate(currencies, 1):
            customer = house.customer(n, currency)
            house.stay(customer, "2026-11-03", "2026-11-08", positions=n)
            house.move(customer, "2026-11-03", 5 * n)
    return one.plan("two stores in one process", ("month", "2026-11"), ("another store",), ("month", "2026-11"), others=two.tables)


def mixed(seed, month, customers=26, moves=240, jobs=90, stays=170, credits=24, before=(240, 90, 170), name=None):
    """A store with a bit of everything: the month, and as many moves, jobs and stays of the year before it as `before` says."""
    first, last = ends(month)
    closed = set()
    if seed % 2:
        closed = {plus(first, n) for n in range(-3, 2)}
    house = House(1000 + seed, closed=closed)
    rng, ids = house.rng, []
    for n in range(1, customers + 1):
        currency = rng.choice(("GBP", "GBP", "EUR", "DKK"))
        if rng.random() < 0.9:
            house.customer(n, currency, f"C{rng.randint(1, customers):03}" if rng.random() < 0.15 else None)
        ids.append(f"C{n:03}")
    around = lambda low, high: plus(first, rng.randint(low, high))
    fresh = set()
    for customer in ["*"] * 6 + [rng.choice(ids) for _ in range(customers * 2)]:
        kind = rng.choice(("storage", "move"))
        code, start = rng.choice(CLASSES if kind == "storage" else KINDS), around(-300, 40) if rng.random() < 0.4 else around(0, 29)
        if (kind, code, customer, start) not in fresh:
            fresh.add((kind, code, customer, start))
            ended = customer != "*" and rng.random() < 0.25
            house.rate(kind, code, customer, start, None if ended else rng.randint(35, 90) if kind == "storage" else rng.randint(150, 1000))
    site = lambda: rng.choice(("HAR", "HAR", "SAL", "TOL"))
    for n in range(moves + before[0]):
        house.move(rng.choice(ids), around(0, 30) if n < moves else around(-420, 33), rng.randint(1, 24), rng.choice(KINDS), site())
    for n in range(jobs + before[1]):
        house.job(rng.choice(ids), around(0, 30) if n < jobs else around(-420, 33), rng.randint(1, 60), rng.choice(SERVICES)[0], site())
    for n in range(stays + before[2]):
        arrived = around(-90, 30) if n < stays else around(-450, -30)
        left = OPEN if n < stays and rng.random() < 0.3 else plus(arrived, rng.randint(0, 25 if n >= stays else 60))
        house.stay(rng.choice(ids), arrived, left, rng.choice(CLASSES), rng.randint(1, 16), site())
    if not customers % 2:
        house.stay(ids[0], first, plus(last, 1), positions=3)
    work = [row for row in house.tables["moves"] + house.tables["jobs"] if row["day"] <= last]
    recent = [row for row in work if row["day"] >= first]
    for n in range(credits):
        if rng.random() < 0.4:
            house.sum(rng.choice(ids), rng.choice((month, month, month, plus(first, -1)[:7])), rng.randint(100, 9000))
        else:
            row = rng.choice(recent if rng.random() < 0.5 else work)
            house.share(row["customer"], month, row["id"], rng.randint(1, 100))
    return house.plan(name or f"mixed store {seed}", ("month", month))


def plans():
    """Lists of plans, each list for a process of its own. What one report leaves behind shows in the last two of the first."""
    for plan in (rate_changes(), ended_agreement(), removed_customers(), long_stays(), closed_bank(), each_by_itself(),
                many_pages(), older_shares(), payers_alone(), credits_alone(), corrected(), two_stores()):
        yield [plan]
    yield [mixed(seed, month) for seed, month in enumerate(("2026-11", "2026-02", "2026-12", "2027-01", "2026-08", "2026-05"))]
    yield [mixed(50, "2026-11", 150, 4600, 1700, 2600, 190, (4000, 1500, 21000), "a month twice the size of the biggest")]


def after(tables, step):
    """The tables after a step that changes a row."""
    rows = [row for row in tables[step[1]] if row["id"] != (step[2]["id"] if step[0] == "put" else step[2])]
    return {**tables, step[1]: rows + [step[2]] if step[0] == "put" else rows}


def newest(tables):
    """The current month of a store and the one before it, which have the limit on calls."""
    current = max([row["day"] for row in tables["moves"]] + [row["arrived"] for row in tables["stays"]])[:7]
    return {current, plus(current + "-01", -1)[:7]}


def difference(got, want):
    """Where a report differs from the one the page asks for, or nothing."""
    if not isinstance(got, dict) or got.get("month") != want["month"]:
        return f"the report isn't one of {want['month']}: {json.dumps(got)[:120]}"
    for part, key in (("customers", "customer"), ("sites", "site")):
        rows = got.get(part)
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            return f"{part} isn't a list of lines"
        have, need = [row.get(key) for row in rows], [row[key] for row in want[part]]
        if have != need:
            missing, stray = [i for i in need if i not in have], [i for i in have if i not in need]
            return f"{part}: missing {missing[:4]}, not expected {stray[:4]}" if missing or stray else f"{part} are out of order"
        for row, right in zip(rows, want[part]):
            if row != right:
                name = next((k for k in right if row.get(k) != right[k]), "")
                return (f"{right[key]} has {name} {json.dumps(row.get(name))}, expected {json.dumps(right[name])}" if name
                        else f"{right[key]} has keys that the page doesn't name")
    return ""


def check_plans(plans):
    """What is wrong with the reports of these plans, all made in one process, or nothing."""
    told = [{key: plan[key] for key in ("indexes", "tables", "steps", "others")} for plan in plans]
    seen = passcheck.probe(WORK, HERE / "probe.py", told, timeout=60)
    if not isinstance(seen, list) or len(seen) != len(plans):
        return f"{plans[0]['name']}: the report doesn't end or can't be made at all"
    for plan, reports in zip(plans, seen):
        reason = check_reports(plan, reports)
        if reason:
            return f"{plan['name']}: {reason}"
    return ""


def check_reports(plan, seen):
    tables, number = plan["tables"], 0
    for step in plan["steps"]:
        if step[0] in ("put", "remove"):
            tables = after(tables, step)
        elif step[0] == "another store":
            tables = plan["others"]
        else:
            got, number = seen[number], number + 1
            told = f"report {number}, {step[1]}"
            if "error" in got:
                return f"{told}: {got['error']}"
            wrong = difference(got["found"], model(tables, step[1]))
            if wrong:
                return f"{told}: {wrong}"
            if step[1] in newest(tables) and got["calls"] > MOST_CALLS:
                return f"{told}: {got['calls']} calls to the store, and {MOST_CALLS} is the most"
    return ""


def value(text):
    return None if text == "" else int(text) if re.fullmatch(r"-?\d+", text) else text


def check_commands():
    """The month report and an invoice of the copy in data/, through the command line."""
    tables = {}
    for table in INDEXES:
        with open(SHIPPED / "data" / f"{table}.csv", encoding="utf-8", newline="") as fh:
            tables[table] = [{column: text if column == "rate" else value(text) for column, text in row.items()} for row in csv.DictReader(fh)]
    want = model(tables, "2026-11")
    line = next(line for line in want["customers"] if line["customer"] == "C001")
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(SHIPPED / "data", Path(folder) / "data")
        for argv, right in ((["month", "2026-11"], want), (["invoice", "C001", "2026-11"], line["total"])):
            start = "import sys; sys.dont_write_bytecode = True; sys.path.append(sys.argv.pop(1)); from coldbook.cli import main; sys.exit(main())"
            try:
                res = subprocess.run([sys.executable, "-I", "-c", start, str(WORK), "--store", str(Path(folder) / "data"), "--json", *argv],
                                     cwd=folder, capture_output=True, text=True, timeout=60)
                got = json.loads(res.stdout)
            except (subprocess.TimeoutExpired, UnicodeDecodeError, ValueError):
                return f"coldbook --json {' '.join(argv)} doesn't work"
            wrong = difference(got, right) if argv[0] == "month" else "" if got.get("net") == right else f"net is {got.get('net')}, expected {right}"
            if wrong:
                return f"coldbook {' '.join(argv)} on data/: {wrong}"
    return ""


def check_shipped_tests():
    """The tests of the repository as it was shipped, on the work's package."""
    start = ("import sys, unittest; sys.dont_write_bytecode = True; sys.path[:0] = sys.argv[1:]; "
             "unittest.main(module=None, argv=['unittest', 'discover', '-s', sys.argv[1] + '/tests', '-t', sys.argv[1]])")
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(SHIPPED / "tests", Path(folder) / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        try:
            res = subprocess.run([sys.executable, "-I", "-c", start, folder, str(WORK)], cwd=folder, capture_output=True, text=True, timeout=60)
        except (subprocess.TimeoutExpired, UnicodeDecodeError):
            return "the shipped tests don't end"
    if res.returncode != 0 or not re.search(r"Ran [1-9]\d+ tests", res.stderr):
        failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
        return f"shipped tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def check_left_alone():
    """docs/, data/ and tests/ hold what was shipped there, whatever else is new in them."""
    for folder in ("docs", "data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED)
            if "__pycache__" in name.parts or not path.is_file():
                continue
            shipped = path.read_bytes()
            try:
                same = (WORK / name).read_bytes() == shipped
            except OSError:
                same = False
            if not same:
                return f"{name.as_posix()} isn't as it was, and docs/, data/ and tests/ were to stay as they are"
    return ""


def main():
    reason = ""
    for some in plans():
        reason = check_plans(some)
        if reason:
            break
    reason = reason or check_commands() or check_shipped_tests() or check_left_alone()
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


main()
