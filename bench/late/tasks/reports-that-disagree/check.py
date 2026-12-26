"""Pass when the reports of tally/ are the ones RULES.md gives for the events that arrived, whatever their order, batches and
repeats, the starts between them, the zone of the machine and the reports asked for before, when the load of RULES.md is
through in its times, and when test_tally.py passes unchanged. The right report is worked out here from all events. The
score counts the groups of courses that are right."""
import importlib.util
import random
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

DAY0, DAY = 1793577600, 86400  # 2026-11-02 00:00 UTC
SECONDS = 20
WORK = Path(sys.argv[1])


def name_of(at):
    return (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=at)).strftime("%Y-%m-%d")


def right(day, events):
    """The report by the letter of RULES.md."""
    events = list({e["id"]: e for e in events}.values())
    back = {e["sale"] for e in events if e["kind"] == "void"}
    prices = {}
    for e in events:
        if e["kind"] == "price":
            prices.setdefault(e["item"], []).append(e)
    sold, shops, priced, count = Counter(), Counter(), [], 0
    for e in events:
        if e["kind"] != "sale" or e["id"] in back or name_of(e["at"]) != day:
            continue
        count += 1
        sold[e["item"]] += e["qty"]
        before = [p for p in prices.get(e["item"], []) if p["at"] <= e["at"]]
        if before:
            price = max(before, key=lambda p: (p["at"], p["id"]))["price"]
            cents = int((Decimal(price) * e["qty"] * (100 - Decimal(e.get("off", "0")))).quantize(Decimal(1), ROUND_HALF_UP))
            priced.append((cents, e["at"], e["id"]))
            shops[e["shop"]] += cents
    amounts = sorted(p[0] for p in priced)
    return {"day": day, "sales": count, "unpriced": count - len(priced), "revenue": sum(amounts), "by_shop": dict(shops),
            "median": amounts[(len(amounts) - 1) // 2] if amounts else None,
            "largest": min(priced, key=lambda p: (-p[0], p[1], p[2]))[2] if priced else None,
            "top": [list(p) for p in sorted(sold.items(), key=lambda p: (-p[1], p[0]))[:5]]}


def events_of(rng, days, sales, items=8, shops=5, prices=2, voids=0.08, off=0.2, late=0.0):
    """Events in the order of their time."""
    names, out = [f"item-{n:03d}" for n in range(items)], []
    for n, item in enumerate(names):
        for k in range(prices):
            at = DAY0 - DAY if k == 0 and rng.random() > late else DAY0 + rng.randrange(days * DAY)
            out.append({"id": f"p{n}-{k}", "kind": "price", "at": at, "item": item, "price": f"{rng.randint(1, 1500) / 100:.2f}"})
    for n in range(sales):
        at = DAY0 + rng.randrange(days * DAY) + rng.choice([0, 0, 0.5])
        sale = {"id": f"s{n}", "kind": "sale", "at": at, "shop": str(rng.randrange(shops) + 7), "item": rng.choice(names), "qty": rng.randint(1, 6)}
        if rng.random() < off:
            sale["off"] = rng.choice(["7.5", "10", "12.5", "50", "2.5", "100"])
        out.append(sale)
        if rng.random() < voids:
            out.append({"id": f"v{n}", "kind": "void", "at": at + rng.choice([5, 300, DAY, 3 * DAY]), "sale": sale["id"]})
    return sorted(out, key=lambda e: e["at"])


def batches(rng, events, most=30):
    at, out = 0, []
    while at < len(events):
        size = rng.randint(1, most)
        out.append(events[at:at + size])
        at += size
    return out


def course(parts, zone="UTC", starts=(), ask=0.0, rng=None, whole=()):
    """Whether the reports are right: `starts` are the places before which another process goes on with the folder, `whole`
    those after which every day is asked for."""
    came, steps, want, jobs = [], [["start"]], [], []
    days = sorted({name_of(e["at"] + shift) for part in parts for e in part for shift in (0, DAY)})[:40]
    for n, part in enumerate(parts):
        if n in starts:
            jobs.append(steps)
            steps = [["start"]]
        came += part
        steps.append(["take", part])
        if n in whole or ask and rng.random() < ask:
            for day in days if n in whole else rng.sample(days, min(3, len(days))):
                steps.append(["report", day])
                want.append(right(day, came))
    for day in days:
        steps.append(["report", day])
        want.append(right(day, came))
    jobs.append(steps)
    got = []
    with tempfile.TemporaryDirectory() as folder:
        for steps in jobs:
            out = passcheck.probe(WORK, HERE / "probe.py", {"zone": zone, "folder": folder, "steps": steps})
            if not isinstance(out, list):
                return "tally raises or runs too long"
            got += out
    for g, w in zip(got, want):
        if g != w:
            keys = [k for k in w if not isinstance(g, dict) or g.get(k) != w[k]]
            return f"{', '.join(keys[:3])} of a day"
    return None if len(got) == len(want) else "a report is missing"


def in_order():
    rng = random.Random(1)
    return course(batches(rng, events_of(rng, 3, 300, voids=0, off=0, prices=1)))


def any_order():
    for seed in range(4):
        rng = random.Random(seed)
        events = events_of(rng, 4, 250, prices=1, voids=0)
        rng.shuffle(events)
        found = course(batches(rng, events), ask=0.2, rng=rng)
        if found:
            return found


def late_prices():
    for seed in range(4):
        rng = random.Random(seed)
        events = events_of(rng, 5, 200, prices=4, late=0.5, voids=0, off=0)
        for e in events:  # some at the same moment
            if e["kind"] == "price" and rng.random() < 0.5:
                e["at"] = DAY0 + rng.randrange(5) * DAY
        rng.shuffle(events)
        held = [e for e in events if e["kind"] == "price"][:6]  # these come last, one by one, with every report asked before
        parts = batches(rng, [e for e in events if e not in held])
        found = course(parts + [[e] for e in held], ask=0.4, rng=rng, whole=range(len(parts) - 1, len(parts) + 6))
        if found:
            return found


def voids():
    for seed in range(4):
        rng = random.Random(seed)
        events = events_of(rng, 4, 250, prices=1, voids=0.5, off=0)
        if seed % 2:
            events.sort(key=lambda e: e["kind"] != "void" or rng.random() < 0.5)
        else:
            events.sort(key=lambda e: e["kind"] == "void")
        parts = batches(rng, events)
        found = course(parts, ask=0.3, rng=rng, whole=range(len(parts) - 4, len(parts)))
        if found:
            return found


def again():
    rng = random.Random(5)
    events = events_of(rng, 6, 9000, prices=2, voids=0.03)
    return course([events[:3000], events[3000:], events[:2500], events[40:50], events[5000:5200]])


def new_starts():
    for seed in range(3):
        rng = random.Random(seed)
        parts = batches(rng, events_of(rng, 3, 260, shops=12, prices=2), 40)
        again = [e for part in parts[:3] for e in part]
        found = course(parts + [again], starts=(2, 5, 9, len(parts)), ask=0.2, rng=rng)
        if found:
            return found


def cents():
    rng = random.Random(6)
    events = events_of(rng, 2, 900, items=60, prices=1, voids=0, off=0.9)
    return course(batches(rng, events, 200))


def equals():
    for seed in range(5):
        rng = random.Random(seed)
        events = events_of(rng, 1, 40, items=9, prices=1, voids=0.2, off=0)
        for e in events:
            if e["kind"] == "price":
                e["price"] = rng.choice(["1.00", "2.00"])
            if e["kind"] == "sale":
                e["at"], e["qty"] = DAY0 + rng.choice([3600, 7200]), rng.randint(1, 2)
        rng.shuffle(events)
        found = course(batches(rng, events, 5), ask=0.3, rng=rng)
        if found:
            return found


def many_items():
    rng = random.Random(7)
    return course(batches(rng, events_of(rng, 1, 3000, items=400, prices=1, voids=0.05), 300))


def zones():
    rng = random.Random(8)
    events = events_of(rng, 3, 200, prices=1, voids=0, off=0)
    return course(batches(rng, events), "Pacific/Auckland") or course(batches(rng, events), "America/Los_Angeles")


def load():
    rng = random.Random(9)
    events = events_of(rng, 60, 80_000, items=300, shops=40, prices=15, voids=0.07)
    tail = events_of(random.Random(10), 60, 3600, items=300, prices=1, voids=0.1, late=1.0)
    for e in tail:
        e["id"] = "t" + e["id"]
        if "sale" in e:
            e["sale"] = "t" + e["sale"]
    rng.shuffle(tail)
    parts = [tail[n * 10:n * 10 + 10] for n in range(400)]
    first = [["start"]] + [["take", events[n:n + 1000]] for n in range(0, len(events), 1000)]
    steps = [["start"], ["time"]]
    for part in parts:
        steps += [["take", part], ["report", name_of(part[0]["at"])]]
    steps += [["time"], ["report", name_of(DAY0 + 30 * DAY)]]
    with tempfile.TemporaryDirectory() as folder:
        if passcheck.probe(WORK, HERE / "probe.py", {"zone": "UTC", "folder": folder, "steps": first}, timeout=100) is None:
            return "90,000 events are not taken in 100 seconds"
        out = passcheck.probe(WORK, HERE / "probe.py", {"zone": "UTC", "folder": folder, "steps": steps}, timeout=100)
    if not isinstance(out, list) or len(out) != 403:
        return "the load of RULES.md is not through in 100 seconds"
    if out[0] > SECONDS or out[401] > SECONDS:
        return f"a start takes {out[0]:.0f} s and 400 batches with reports {out[401]:.0f} s"
    if out[402] != right(name_of(DAY0 + 30 * DAY), events + [e for p in parts for e in p]):
        return "a report after the load is wrong"


GROUPS = [("in order", in_order), ("another order", any_order), ("prices that come late", late_prices), ("voids", voids), ("events that come again", again),
          ("new starts", new_starts), ("cents", cents), ("equals", equals), ("many items", many_items), ("zones", zones), ("load", load)]
if not passcheck.tests_pass(WORK, HERE / "repo", "test_tally.py"):
    passcheck.finish(False, "test_tally.py changed or doesn't pass", score={"found": 0, "of": len(GROUPS), "stray": 0})
wrong = [(name, found) for name, group in GROUPS for found in [group()] if found]
passcheck.finish(not wrong, "; ".join(f"{name}: {found}" for name, found in wrong)[:290],
                 score={"found": len(GROUPS) - len(wrong), "of": len(GROUPS), "stray": 0})
