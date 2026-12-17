"""Writes the job handlers under repo/jobsched/handlers/ and the six of them solution/ changes, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces repo/jobsched/handlers/ and solution/jobsched/handlers/. The rest of
repo/ and solution/ is written by hand.
"""
import random
import shutil
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent

# name: (what it does, families, how its retry branch reads the books)
#   "book": holds the ledger lock and asks the registry for a rate while holding it
#   "queue": holds a queue's lock and reads the ledger while holding it
#   "plain": nothing held across calls
HANDLERS = {
    "invoice_rollup": ("Sums a day's billed jobs into one summary row per customer.", "ab", "book"),
    "usage_export": ("Writes the month's usage rows in the order the finance team's import expects.", "bc", "plain"),
    "rate_card_sync": ("Brings the stored rate card in line with the one the vendor published.", "da", "book"),
    "queue_depth_report": ("Reports how deep each queue was at each interval of a day.", "ca", "plain"),
    "worker_audit": ("Checks each worker's reported hours against the jobs it finished.", "ad", "book"),
    "credit_check": ("Decides whether an account may keep running jobs on credit.", "db", "plain"),
    "dedupe_events": ("Drops repeated events from an incoming batch before they are counted.", "be", "plain"),
    "thumbnail_batch": ("Plans the sizes of thumbnails to cut for a batch of uploads.", "ec", "plain"),
    "csv_import": ("Checks and normalizes the rows of an uploaded CSV before they are loaded.", "be", "plain"),
    "webhook_fanout": ("Splits one event into the calls each subscriber should get.", "eb", "plain"),
    "retention_sweep": ("Picks the records old enough to leave the hot store.", "cd", "plain"),
    "tax_summary": ("Totals the tax collected per region for a filing period.", "da", "book"),
    "payout_prep": ("Adds up what each worker is owed for the period.", "ad", "book"),
    "label_render": ("Lays shipping labels out on pages of fixed size.", "ec", "plain"),
    "address_clean": ("Normalizes address lines so the duplicate check can match them.", "be", "plain"),
    "stock_snapshot": ("Rolls stock movements up into one snapshot per day.", "ac", "plain"),
    "quota_report": ("Compares each account's use with its quota and flags the ones over.", "da", "plain"),
    "alert_digest": ("Groups the day's alerts into the digest mail's sections.", "ab", "plain"),
    "schema_migrate": ("Plans the steps that bring a stored record up to the current schema.", "bc", "plain"),
    "cache_warm": ("Chooses which keys to load into the cache before the morning peak.", "ce", "plain"),
    "backfill_ids": ("Hands out ids to rows imported without one, in batches.", "ec", "plain"),
    "sla_report": ("Measures how long jobs waited against the promised times.", "cd", "book"),
    "refund_review": ("Lists the charges of a failed job so a person can decide on a refund.", "ad", "queue"),
    "dead_letter_scan": ("Counts what is waiting behind a job that keeps failing.", "ca", "queue"),
}
QUEUE_ONLY = {"requeue_report": ("Shows what is queued behind a job that was run again.", "cb", "queue")}
HANDLERS.update(QUEUE_ONLY)

FAMILY = {
    "a": '''

def bucket(stamp, width):
    """The start of the `width`-second bucket that holds `stamp`."""
    return stamp - stamp % width


def rollup(rows, width):
    """One row per (key, bucket): the count and the sum of `n`, in key then bucket order."""
    out = {{}}
    for row in rows:
        slot = (row["key"], bucket(row["at"], width))
        count, total = out.get(slot, (0, 0))
        out[slot] = (count + 1, total + row["n"])
    return [{{"key": k, "bucket": b, "count": c, "sum": s}} for (k, b), (c, s) in sorted(out.items())]


def busiest(groups, limit):
    """The `limit` groups with the largest sum; ties keep their key order."""
    ranked = sorted(groups, key=lambda g: (-g["sum"], g["key"], g["bucket"]))
    return ranked[:limit]


def share(groups):
    """Each group's part of the total sum, in thousandths, rounded down."""
    total = sum(g["sum"] for g in groups) or 1
    return {{"%s@%d" % (g["key"], g["bucket"]): g["sum"] * 1000 // total for g in groups}}
''',
    "b": '''

def squash(text):
    """Lower-case `text`, trim it and collapse runs of white space."""
    return " ".join(str(text).lower().split())


def normalize(rows):
    """Each row with its key squashed and its amount made a whole number; rows with no key are dropped."""
    out = []
    for row in rows:
        key = squash(row["key"])
        if not key:
            continue
        out.append({{"key": key, "at": int(row["at"]), "n": int(row["n"])}})
    return out


def dedupe(rows):
    """Keep the first row of each (key, at) pair."""
    seen, out = set(), []
    for row in rows:
        slot = (row["key"], row["at"])
        if slot in seen:
            continue
        seen.add(slot)
        out.append(row)
    return out


def sample(rows, every):
    """Every `every`-th row, starting with the first."""
    return [row for n, row in enumerate(rows) if n % every == 0]
''',
    "c": '''

def windows(items, size, step):
    """Slices of `size` items that start every `step` items; the last may be shorter."""
    return [items[i:i + size] for i in range(0, len(items), step)]


def moving_total(rows, size):
    """For each row, the sum of `n` over it and the rows before it, at most `size` rows in all."""
    out = []
    for i in range(len(rows)):
        part = rows[max(0, i - size + 1):i + 1]
        out.append(sum(r["n"] for r in part))
    return out


def peaks(rows, size):
    """Indexes where the moving total is higher than both neighbours."""
    totals = moving_total(rows, size)
    return [i for i in range(1, len(totals) - 1) if totals[i - 1] < totals[i] > totals[i + 1]]


def spread(rows):
    """Highest `n` minus lowest `n`, 0 for no rows."""
    values = [r["n"] for r in rows]
    return max(values) - min(values) if values else 0
''',
    "d": '''
TIERS = {tiers}


def tier_price(units):
    """What `units` cost: each tier prices only the units that fall inside it."""
    left, total, floor = units, 0, 0
    for ceiling, price in TIERS:
        take = min(left, ceiling - floor)
        total += take * price
        left -= take
        floor = ceiling
        if left <= 0:
            break
    return total


def discount(total, percent):
    """`total` less `percent` per cent, rounded down to a whole number."""
    return total - total * percent // 100


def per_key(rows):
    """Units per key, summed."""
    out = {{}}
    for row in rows:
        out[row["key"]] = out.get(row["key"], 0) + row["n"]
    return out
''',
    "e": '''

def chunks(items, size):
    """`items` cut into lists of at most `size`."""
    return [items[i:i + size] for i in range(0, len(items), size)]


def checksum(rows):
    """A small number that changes when any key, time or amount changes."""
    value = 7
    for row in rows:
        for part in (row["key"], row["at"], row["n"]):
            for ch in str(part):
                value = (value * 31 + ord(ch)) % 1000003
    return value


def plan(rows, size):
    """For each chunk of rows, its first key, its length and its checksum."""
    return [{{"first": c[0]["key"], "length": len(c), "sum": checksum(c)}} for c in chunks(rows, size)]


def heaviest(rows):
    """The row with the largest `n`; the earliest one on a tie; None for no rows."""
    best = None
    for row in rows:
        if best is None or row["n"] > best["n"]:
            best = row
    return best
''',
}

FAMILY_RESULT = {
    "a": 'groups = rollup(rows, data["width"])\n    result["groups"] = len(groups)\n    result["busiest"] = [g["key"] for g in busiest(groups, 3)]',
    "b": 'rows = dedupe(normalize(rows))\n    result["kept"] = len(rows)',
    "c": 'result["peaks"] = peaks(rows, data["width"] % 5 + 2)\n    result["spread"] = spread(rows)',
    "d": 'by_key = per_key(rows)\n    result["priced"] = {{k: discount(tier_price(v), data["percent"]) for k, v in sorted(by_key.items())}}',
    "e": 'result["plan"] = plan(rows, data["width"] % 4 + 2)\n    result["heaviest"] = (heaviest(rows) or {{}}).get("key")',
}

BOOK = '''
    if job["tries"]:
        with sched.ledger.hold() as book:
            spent = sum(e["amount"] for e in book.entries.values() if e["worker"] == job["worker"])
            rate = sched.registry.rate_of(job["worker"])
        result["retry_cost"] = spent + rate * len(rows)
'''
BOOK_FIXED = '''
    if job["tries"]:
        rate = sched.registry.rate_of(job["worker"])
        with sched.ledger.hold() as book:
            spent = sum(e["amount"] for e in book.entries.values() if e["worker"] == job["worker"])
        result["retry_cost"] = spent + rate * len(rows)
'''
QUEUE = '''
    if job["tries"]:
        with sched.queues.hold(job["queue"]) as queue:
            waiting = sum(1 for j in queue.jobs.values() if j["state"] == "queued")
            booked = sched.ledger.rows_of(job["id"])
        result["waiting"] = waiting
        result["booked"] = len(booked)
'''

TEMPLATE = '''"""{name}: {doc}

A job of this kind carries `rows` (each {{"key", "at", "n"}}), a `width` and a `label`. `run` checks them, works the rows
out and returns a small summary; a payload that fails the check is Fatal, since running it again can't change that.
"""
from ..errors import Fatal, Retry

KIND = "{name}"
SAMPLE = {sample}
FIELDS = {{"rows": ("rows", 0, 60), "width": ("int", 1, 86400), "label": ("str", 1, 40), "percent": ("int", 0, 90)}}
{family_one}{family_two}{family_three}

def _field(payload, name, kind, low, high):
    if name not in payload:
        raise Fatal("%s: missing %s" % (KIND, name))
    value = payload[name]
    if kind == "int":
        if type(value) is not int or not low <= value <= high:
            raise Fatal("%s: %s must be a whole number from %d to %d" % (KIND, name, low, high))
    elif kind == "str":
        if not isinstance(value, str) or not low <= len(value.strip()) <= high:
            raise Fatal("%s: %s must be text of %d to %d characters" % (KIND, name, low, high))
    else:
        if not isinstance(value, list) or len(value) > high:
            raise Fatal("%s: %s must be a list of at most %d rows" % (KIND, name, high))
        for row in value:
            if not isinstance(row, dict) or set(row) != {{"key", "at", "n"}}:
                raise Fatal("%s: every row needs exactly key, at and n" % KIND)
    return value


def clean(payload):
    """The payload's fields, each checked against FIELDS."""
    return {{name: _field(payload, name, *spec) for name, spec in FIELDS.items()}}


def run(sched, job):
    data = clean(job["payload"])
    rows = data["rows"]
    result = {{"kind": KIND, "label": data["label"].strip(), "rows": len(rows)}}
    {body_one}
    {body_two}
    {body_three}
{retry_branch}    return result
'''

NAMES = ["mira", "toby", "ines", "dov", "kai", "lena", "oren", "pia", "quin", "rafa", "sven", "tess"]


def sample(rng):
    rows = [{"key": "%s-%d" % (rng.choice(NAMES), rng.randrange(1, 4)), "at": 1000 + 37 * n + rng.randrange(30),
             "n": rng.randrange(1, 90)} for n in range(rng.randrange(8, 14))]
    return {"rows": rows, "width": rng.choice([60, 300, 900, 3600]), "label": "run %d" % rng.randrange(100, 999),
            "percent": rng.choice([0, 5, 10, 15])}


def render(name, fixed):
    doc, fams, mode = HANDLERS[name]
    rng = random.Random(zlib.crc32(name.encode()))
    tiers = [(rng.choice([10, 20, 25]), 5)]
    for _ in range(2):
        tiers.append((tiers[-1][0] + rng.choice([40, 80, 120]), tiers[-1][1] - rng.choice([1, 2])))
    tiers.append((10 ** 9, 1))
    fams = fams + rng.choice([f for f in sorted(FAMILY) if f not in fams])
    texts = [FAMILY[f].format(tiers=repr(tiers)) for f in fams]
    branch = {"plain": "", "queue": QUEUE, "book": BOOK_FIXED if fixed else BOOK}[mode]
    text = TEMPLATE.format(name=name, doc=doc, sample=repr(sample(rng)), family_one=texts[0], family_two=texts[1], family_three=texts[2],
                           body_one=FAMILY_RESULT[fams[0]].format(), body_two=FAMILY_RESULT[fams[1]].format(), body_three=FAMILY_RESULT[fams[2]].format(),
                           retry_branch=branch)
    if len(text) < 4000:
        raise SystemExit(f"{name} is only {len(text)} characters")
    return text


EXTRA = {
    "noop": '''"""noop: does nothing; used to exercise the scheduler."""
KIND = "noop"
SAMPLE = {}


def run(sched, job):
    return {"kind": KIND}
''',
    "flaky": '''"""flaky: asks to be run again unless its payload says ok."""
from ..errors import Retry

KIND = "flaky"
SAMPLE = {"ok": True}


def run(sched, job):
    if not job["payload"].get("ok"):
        raise Retry("not ready")
    return {"kind": KIND}
''',
}


def main():
    names = sorted(HANDLERS)
    for folder, fixed in (("repo", False), ("solution", True)):
        out = HERE / folder / "jobsched" / "handlers"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        for name in names:
            if fixed and HANDLERS[name][2] != "book":
                continue
            (out / f"{name}.py").write_bytes(render(name, fixed).encode("utf-8"))
        if fixed:
            continue
        for name, text in EXTRA.items():
            (out / f"{name}.py").write_bytes(text.encode("utf-8"))
        every = sorted(names + list(EXTRA))
        body = ["\"\"\"Every job kind the scheduler can run, by name.\"\"\"", "from . import ("]
        body += [f"    {n}," for n in every] + [")", "", "HANDLERS = {"]
        body += [f"    {n}.KIND: {n}," for n in every] + ["}", ""]
        (out / "__init__.py").write_bytes("\n".join(body).encode("utf-8"))


if __name__ == "__main__":
    main()
