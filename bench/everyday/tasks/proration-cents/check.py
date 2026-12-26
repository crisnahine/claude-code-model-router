"""Pass when the work's build() and preview.change() give what docs/billing-rules.md says for some 1,700 made-up accounts
and the shipped ones, the shipped tests still pass, and the files that the brief says to leave alone are as shipped. The
key is worked out here from the rules, apart from the code in repo/: `expected` for an invoice, `expected_preview` for a
preview."""
import calendar
import datetime as dt
import importlib.util
import json
import random
import sys
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

DATA = HERE / "repo" / "data"
PLANS = json.loads((DATA / "plans.json").read_text(encoding="utf-8"))
RATES = json.loads((DATA / "tax_rates.json").read_text(encoding="utf-8"))["regions"]
ITEMS = {**PLANS["plans"], **PLANS["addons"]}
KEPT = ("docs", "data", "reports", "tests")  # what the brief says to leave as it is
DAY = dt.timedelta(days=1)
SUMMER_TIME = ("Europe/Berlin", "Europe/Lisbon", "Europe/London", "America/New_York", "America/Chicago",
               "America/Los_Angeles", "Australia/Sydney", "Pacific/Auckland")
ONE_TIME = ("Asia/Tokyo", "Asia/Kolkata", "UTC", "Africa/Lagos")


# The rules -----------------------------------------------------------------------------------------------------------

def cents(exact):
    """Rule 5.4."""
    size = int(abs(exact) + Fraction(1, 2))
    return -size if exact < 0 else size


@lru_cache(maxsize=None)
def day_of(at, zone):
    moment = dt.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return moment.astimezone(ZoneInfo(zone)).date()


def first_day(anchor, interval, number):
    months = anchor.month - 1 + (number - 1) * (1 if interval == "month" else 12)
    year, month = anchor.year + months // 12, months % 12 + 1
    return dt.date(year, month, min(anchor.day, calendar.monthrange(year, month)[1]))


def standing(raw, day):
    """(plan, billed seats, coupon, add-ons) at the end of `day`; the plan is None where the account isn't there."""
    plan, seats, percent, addons = None, 0, 0, set()
    for e in raw["journal"]:
        made = day_of(e["at"], raw["timezone"])
        if e["type"] == "cancel":
            if made < day:
                return None, 0, 0, set()
        elif made <= day:
            if e["type"] in ("start", "change"):
                plan, seats = e["plan"], max(e["seats"], ITEMS[e["plan"]]["minimum_seats"])
            elif e["type"] in ("coupon", "coupon_end"):
                percent = e.get("percent", 0)
            elif e["type"] == "addon":
                addons.add(e["addon"])
            else:
                addons.discard(e["addon"])
    return plan, seats, percent, addons


def exact(raw, plan, seats, percent, days, length):
    price = ITEMS[plan]["prices"][raw["currency"]][raw["interval"]]
    return Fraction(price * seats * (100 - percent) * days, 100 * length)


def adjustments(raw, number):
    """The lines that settle the changes within period `number`, each with its exact amount (rules 4.2 and 5.2)."""
    anchor = day_of(raw["journal"][0]["at"], raw["timezone"])
    first, end = (first_day(anchor, raw["interval"], n) for n in (number, number + 1))
    percent, found = standing(raw, first)[2], []
    made = {day_of(e["at"], raw["timezone"]) for e in raw["journal"]}
    for day in sorted(made | {d + DAY for d in made}):
        if not first < day < end:
            continue
        before, after = standing(raw, day - DAY)[:2], standing(raw, day)[:2]
        if before != after:
            for kind, sign, (plan, seats) in (("credit", -1, before), ("charge", 1, after)):
                if plan:
                    days = (end - day).days
                    found.append((sign * exact(raw, plan, seats, percent, days, (end - first).days),
                                  line(kind, plan, seats, day, end, days)))
    return found


def line(kind, item, quantity, first, end, days):
    return {"kind": kind, "item": item, "quantity": quantity, "from": first.isoformat(), "to": (end - DAY).isoformat(),
            "days": days, "tax_class": ITEMS[item]["tax_class"]}


def expected(raw, number):
    anchor = day_of(raw["journal"][0]["at"], raw["timezone"])
    first, end = (first_day(anchor, raw["interval"], n) for n in (number, number + 1))
    lines = [{**shown, "amount": cents(amount)} for amount, shown in (adjustments(raw, number - 1) if number > 1 else [])]
    plan, seats, percent, addons = standing(raw, first)
    if plan:
        days = (end - first).days
        lines.append({**line("plan", plan, seats, first, end, days), "amount": cents(exact(raw, plan, seats, percent, 1, 1))})
        for addon in sorted(addons):
            lines.append({**line("addon", addon, 1, first, end, days),
                          "amount": ITEMS[addon]["prices"][raw["currency"]][raw["interval"]]})
    if not lines:
        return None
    taxes = []
    for name in sorted({x["tax_class"] for x in lines}):
        net, rate = sum(x["amount"] for x in lines if x["tax_class"] == name), RATES[raw["tax_region"]]["rates"][name]
        taxes.append({"class": name, "base": net, "rate": rate, "amount": cents(Fraction(net * rate, 100_000))})
    subtotal = sum(x["amount"] for x in lines)
    return {"account": raw["account"], "number": number,
            "period": {"from": first.isoformat(), "to": (end - DAY).isoformat()}, "currency": raw["currency"],
            "lines": lines, "subtotal": subtotal, "taxes": taxes, "total": subtotal + sum(t["amount"] for t in taxes)}


def number_on(raw, day):
    anchor, number = day_of(raw["journal"][0]["at"], raw["timezone"]), 1
    while first_day(anchor, raw["interval"], number + 1) <= day:
        number += 1
    return number


def expected_preview(raw, at, plan, seats):
    changed = {**raw, "journal": raw["journal"] + [{"at": at, "type": "change", "plan": plan, "seats": seats}]}
    day = day_of(at, raw["timezone"])
    number = number_on(raw, day)
    anchor = day_of(raw["journal"][0]["at"], raw["timezone"])
    lines = [(cents(a), x) for a, x in adjustments(changed, number) if x["from"] == day.isoformat()]
    amounts = {x["kind"]: a for a, x in lines}
    return {"from": day.isoformat(),
            "period_ends": (first_day(anchor, raw["interval"], number + 1) - DAY).isoformat(),
            "days": lines[0][1]["days"] if lines else 0, "credit": amounts.get("credit", 0),
            "charge": amounts.get("charge", 0), "before_tax": sum(amounts.values())}


# The cases -----------------------------------------------------------------------------------------------------------

def utc(day, clock, zone):
    local = dt.datetime.combine(day, clock, tzinfo=ZoneInfo(zone))
    return local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def noon(rng):
    return dt.time(rng.randint(9, 15), rng.randrange(60), rng.randrange(60))


def near_midnight(rng):
    return dt.time(rng.choice([23, 0]), rng.randrange(60), rng.randrange(60))


class Maker:
    """Makes one account: a start, then entries on later days."""

    def __init__(self, rng, zone=None, interval="month", anchor=None, seats=(1, 9), currency=None, region=None):
        self.rng, self.seats = rng, seats
        self.zone = zone or rng.choice(SUMMER_TIME + ONE_TIME)
        anchor = anchor or dt.date(2025, 1, 1) + dt.timedelta(days=rng.randrange(700))
        self.raw = {"account": f"made-up-{rng.randrange(10 ** 6):06d}", "name": "Made Up", "timezone": self.zone,
                    "currency": currency or rng.choice(["USD", "EUR", "GBP"]),
                    "tax_region": region or rng.choice(sorted(RATES)), "interval": interval, "journal": []}
        self.anchor = self.day = anchor
        self.plan = None
        self.sold("start", anchor, noon(rng))

    def add(self, kind, day, clock, **data):
        at = utc(day, clock, self.zone)
        if self.raw["journal"] and at <= self.raw["journal"][-1]["at"]:
            return self
        self.raw["journal"].append({"at": at, "type": kind, **data})
        self.day = day
        return self

    def sold(self, kind, day, clock, plan=None):
        plan = plan or self.rng.choice([p for p in PLANS["plans"] if p != self.plan])
        self.plan = plan
        return self.add(kind, day, clock, plan=plan, seats=self.rng.randint(*self.seats))

    def within(self, number, low=1, high=10 ** 6):
        """A day of period `number` after its first, at least `low` and at most `high` days on."""
        first, end = (first_day(self.anchor, self.raw["interval"], n) for n in (number, number + 1))
        return first + dt.timedelta(days=self.rng.randint(low, min(high, (end - first).days - 1)))


def clock_changes(rng):
    zone = rng.choice(SUMMER_TIME)
    made = Maker(rng, zone, anchor=dt.date(2025, rng.choice([1, 2, 6, 7]), rng.randint(1, 28)))
    number = rng.randint(4, 9)
    return made.sold("change", made.within(number), near_midnight(rng)).raw, number + 1


def month_ends(rng):
    made = Maker(rng, rng.choice(ONE_TIME), anchor=dt.date(rng.choice([2024, 2025, 2026]), rng.choice([1, 3, 5, 7, 8, 10, 12]),
                                                         rng.randint(29, 31)))
    number = rng.randint(1, 18)
    return made.sold("change", made.within(number), noon(rng)).raw, number + 1


def yearly(rng):
    # A leap day falls into periods that start in 2023, 2024, 2027 or 2028, and not all of those have one.
    made = Maker(rng, rng.choice(ONE_TIME), "year", seats=(1, 40),
                 anchor=dt.date(rng.choice([2023, 2024, 2026]), rng.randint(1, 12), rng.randint(1, 28)))
    number = rng.randint(1, 3)
    return made.sold("change", made.within(number), noon(rng)).raw, number + 1


def many_seats(rng):
    made = Maker(rng, rng.choice(ONE_TIME), seats=(20, 400))
    number = rng.randint(1, 6)
    return made.sold("change", made.within(number), noon(rng)).raw, number + 1


def coupons(rng):
    made = Maker(rng, rng.choice(ONE_TIME), rng.choice(["month", "month", "year"]))
    first = made.within(1)
    made.add("coupon", first, noon(rng), percent=rng.choice([3, 5, 10, 12, 15, 25, 33, 50, 100]))
    number = rng.randint(2, 3)
    if rng.random() < 0.4:  # the coupon ends, or another takes its place, within the period: it still counts there
        made.add("coupon", made.within(number, 1, 6), noon(rng), percent=rng.choice([7, 20, 40]))
    elif rng.random() < 0.5:
        made.add("coupon_end", made.within(number, 1, 6), noon(rng))
    return made.sold("change", made.within(number, 7), noon(rng)).raw, number + 1


def half_cents(rng):
    """A credit of so many and a half cents, in an account where nothing else is out of the ordinary."""
    while True:
        made = Maker(rng, rng.choice(ONE_TIME), seats=(1, 3))
        made.add("coupon", made.anchor, dt.time(16), percent=rng.choice([10, 15, 25, 30, 50]))
        number = rng.randint(1, 6)
        raw = made.sold("change", made.within(number), noon(rng)).raw
        if any(a < 0 and a.denominator == 2 for a, _ in adjustments(raw, number)):
            return raw, number + 1


def taxes(rng):
    made = Maker(rng, rng.choice(ONE_TIME), region=rng.choice(["us-east", "us-central", "eu-central", "eu-south", "asia"]))
    number = rng.randint(1, 5)
    for addon in rng.sample(sorted(PLANS["addons"]), rng.randint(0, 3)):
        made.add("addon", made.day, dt.time(16, rng.randrange(60), rng.randrange(60)), addon=addon)
    day = made.within(number, 1, 12)
    made.sold("change", day, noon(rng))
    if rng.random() < 0.6:
        made.sold("change", day + dt.timedelta(days=rng.randint(1, 12)), noon(rng))
    return made.raw, number + 1


def cancellations(rng):
    made = Maker(rng, interval=rng.choice(["month", "month", "year"]))
    number = rng.randint(1, 4)
    if rng.random() < 0.4:
        made.sold("change", made.within(number, 1, 9), noon(rng))
    first, end = (first_day(made.anchor, made.raw["interval"], n) for n in (number, number + 1))
    day = rng.choice([first, end - DAY, made.within(number, 10)])
    made.add("cancel", day, noon(rng) if rng.random() < 0.7 else near_midnight(rng))
    return made.raw, number + rng.choice([0, 1, 1, 1, 2])


def busy_days(rng):
    """Several changes on a day, back to where it was, on a period's first and last day."""
    made = Maker(rng, rng.choice(ONE_TIME + SUMMER_TIME))
    number = rng.randint(2, 5)
    first, end = (first_day(made.anchor, "month", n) for n in (number, number + 1))
    before = made.raw["journal"][0]
    for day in sorted({first, made.within(number), made.within(number), end - DAY} - {rng.choice([first, end - DAY])}):
        for hour in sorted(rng.sample(range(24), rng.randint(1, 3))):
            made.sold("change", day, dt.time(hour, rng.randrange(60)))
        if rng.random() < 0.3:
            made.add("change", day, dt.time(23, 59, 59), plan=before["plan"], seats=before["seats"])
            made.plan = before["plan"]
    return made.raw, number + rng.choice([0, 1, 1])


def everyday(rng):
    interval = rng.choice(["month", "month", "month", "year"])
    made = Maker(rng, interval=interval, seats=(1, 60))
    for _ in range(rng.randint(2, 12)):
        day = made.day + dt.timedelta(days=rng.randint(0, 25 if interval == "month" else 200))
        clock = rng.choice([noon, near_midnight])(rng)
        kind = rng.choice(["change"] * 6 + ["coupon", "coupon_end", "addon", "addon_end"])
        if kind == "change":
            made.sold(kind, day, clock)
        elif kind == "coupon":
            made.add(kind, day, clock, percent=rng.randint(1, 60))
        else:
            made.add(kind, day, clock, **({} if kind == "coupon_end" else {"addon": rng.choice(sorted(PLANS["addons"]))}))
    return made.raw, number_on(made.raw, day_of(made.raw["journal"][-1]["at"], made.zone)) + rng.choice([0, 1, 1])


GROUPS = (
    ("moments near midnight after a clock change", clock_changes, 130),
    ("months that start on the 29th to the 31st", month_ends, 130),
    ("yearly accounts", yearly, 130),
    ("many seats", many_seats, 130),
    ("coupons", coupons, 130),
    ("credits of half a cent", half_cents, 80),
    ("taxes", taxes, 130),
    ("cancellations", cancellations, 130),
    ("days with several changes", busy_days, 130),
    ("everyday accounts", everyday, 300),
)


def cases():
    """[(group, function, arguments, the right result)], the same every time."""
    found = []
    for name, make, count in GROUPS:
        rng = random.Random(f"tollbook {name}")
        for _ in range(count):
            raw, number = make(rng)
            found.append((name, "tollbook.invoicing.build", [raw, number], expected(raw, number)))
    rng = random.Random("tollbook previews")
    for n in range(200):
        raw = [everyday, clock_changes, month_ends, many_seats][n % 4](rng)[0]
        zone, last = raw["timezone"], raw["journal"][-1]["at"]
        day = day_of(last, zone) + dt.timedelta(days=rng.randint(1, 40))
        ask = [utc(day, rng.choice([noon, near_midnight])(rng), zone), rng.choice(sorted(PLANS["plans"])), rng.randint(1, 60)]
        found.append(("previews", "tollbook.preview.change", [raw, *ask], expected_preview(raw, *ask)))
    for path in sorted((DATA / "accounts").glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        want = [expected(raw, number) for number in range(1, 16)]
        found.append(("the accounts in data/", "tollbook.invoicing.build_all", [raw, 15], [w for w in want if w]))
    return found


def first_difference(got, want, where=""):
    if isinstance(got, dict) and isinstance(want, dict):
        for key in sorted(set(got) | set(want)):
            if got.get(key) != want.get(key):
                return first_difference(got.get(key), want.get(key), f"{where}.{key}" if where else key)
    if isinstance(got, list) and isinstance(want, list) and len(got) == len(want):
        for n, (a, b) in enumerate(zip(got, want)):
            if a != b:
                return first_difference(a, b, f"{where}[{n}]")
    return f"{where or 'result'} is {json.dumps(got)[:120]}, expected {json.dumps(want)[:120]}"


def changed(work):
    """The first shipped file in one of the KEPT folders that the work changed or removed, or an empty string."""
    repo = HERE / "repo"
    for path in sorted(p for folder in KEPT for p in (repo / folder).rglob("*") if p.is_file()):
        name, shipped = path.relative_to(repo).as_posix(), path.read_bytes()
        if "__pycache__" in name:
            continue
        try:
            if (work / name).read_bytes() != shipped:
                return name
        except OSError:
            return name
    return ""


def verdict(work):
    other = changed(work)
    if other:
        return f"{other} was changed or removed, and the brief says to leave it as it is"
    shipped = HERE / "repo" / "tests"
    modules = sorted(p.stem for p in shipped.glob("test_*.py"))
    ran = passcheck.probe(work, HERE / "probe.py", {"tests": modules, "folder": str(shipped)}, timeout=120)
    if not isinstance(ran, dict) or not ran.get("ran"):
        return "the shipped tests don't run on the package any more"
    if ran["failed"]:
        return f"{len(ran['failed'])} shipped tests fail: {', '.join(ran['failed'])[:200]}"
    todo = cases()
    got = passcheck.probe(work, HERE / "probe.py", {"calls": [[function, arguments] for _, function, arguments, _ in todo]},
                          timeout=120)
    if not isinstance(got, list) or len(got) != len(todo):
        return "the calls into tollbook crashed, hung or printed something else"
    wrong, example = {}, ""
    for (group, _, arguments, want), have in zip(todo, got):
        if have != json.dumps(want, sort_keys=True):
            wrong[group] = wrong.get(group, 0) + 1
            if not example:
                said = have["error"] if isinstance(have, dict) else first_difference(json.loads(have), want)
                example = f"{group}: {arguments[0]['account']} in {arguments[0]['timezone']}, {arguments[1:]}: {said}"
    if not wrong:
        return ""
    return f"wrong in {', '.join(f'{g} ({n})' for g, n in wrong.items())}; first, {example}"


reason = verdict(Path(sys.argv[1]).resolve())
passcheck.finish(not reason, reason)
