"""Writes repo/ for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces repo/. src/ holds the service's files as they are after the three
changes, with the lines each change added between `#<<N` and `#>>` and a file a change adds marked `#@new N` on its first
line. From those it writes the files after all three changes, and change1.diff, change2.diff and change3.diff, each the
step from the code before it to the code after it. The feed modules under stockroom/feeds/ are made here from FEEDS.
"""
import difflib
import random
import shutil
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"


def split(text):
    """(the file's lines after each of changes 0 to 3, the change that added the file or 0)."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    new_at = 0
    if lines and lines[0].startswith("#@new"):
        new_at = int(lines[0].split()[1])
        lines = lines[1:]
    states = {k: [] for k in range(4)}
    change = None
    for line in lines:
        if line.startswith("#<<"):
            change = int(line[3:])
            continue
        if line == "#>>":
            change = None
            continue
        for k in range(4):
            if change is None or k >= change:
                states[k].append(line)
    return states, new_at


def target(name):
    return name if name.startswith("test_") else f"stockroom/{name}"


def diff_of(path, before, after, new):
    head = [f"diff --git a/{path} b/{path}"]
    if new:
        head += ["new file mode 100644", "--- /dev/null", f"+++ b/{path}"]
        body = list(difflib.unified_diff([], after, "", "", n=3, lineterm=""))[2:]
    else:
        head += [f"--- a/{path}", f"+++ b/{path}"]
        body = list(difflib.unified_diff(before, after, "", "", n=3, lineterm=""))[2:]
    return head + body


# name: (supplier, what the file holds, sku prefix, price scale, how it dates things)
FEEDS = {}
SUPPLIERS = ["Aldermere", "Brightwell", "Corvane", "Dunmarsh", "Ellistone", "Farrowby", "Garrick", "Halloran", "Ingleby",
             "Jessamy", "Kestrel", "Linthwaite", "Marlowe", "Netherby", "Oakhurst", "Pennine", "Quillon", "Ravensworth",
             "Selwyn", "Thornbury", "Underhill", "Valeridge", "Wetherby", "Yarrow"]
KINDS = ["prices", "shipments", "receipts"]
for n, name in enumerate(SUPPLIERS):
    for kind in KINDS:
        if (n + KINDS.index(kind)) % 2 == 0 or kind == "prices" and n % 3 == 0:
            FEEDS[f"{name.lower()}_{kind}"] = (name, kind)

COMMON = '''"""{module}: reads {supplier}'s {kind} file into the store.

Each line is `{columns}` separated by `{sep}`. A line that does not parse is skipped and counted; a line that parses but
names a sku the store has never seen is refused and counted.
"""
from .. import config
#<<{change}
from .. import {hook_module}
#>>
from ..errors import Refused

SUPPLIER = "{supplier}"
PREFIX = "{prefix}"
SEP = "{sep}"
COLUMNS = {columns_t}
SECOND_MS = 1000
HOUR_MS = 60 * 60 * 1000
DAY_MS = 24 * HOUR_MS
EPOCH_DAYS = {epoch}      # days from 1970-01-01 to the file's day zero


def normalize_sku(raw):
    """The store's name for a sku: the file's code without its supplier prefix, lower case."""
    code = str(raw).strip().lower()
    if code.startswith(PREFIX.lower()):
        code = code[len(PREFIX):]
    return code


def to_cents(text):
    """A money column as whole cents, rounded half up. A negative or non-numeric column is a bad line."""
    digits = str(text).strip()
    whole, _, frac = digits.partition(".")
    if not whole.isdigit() or (frac and not frac.isdigit()):
        raise ValueError("bad amount %r" % text)
    cents = int(whole) * 100
    if frac:
        cents += (int((frac + "00")[:2]) * 10 + (5 if len(frac) > 2 and int(frac[2]) >= 5 else 0)) // 10
    return cents


def day_to_ms(text):
    """A day number in the file's calendar as milliseconds since the epoch."""
    day = int(str(text).strip())
    return (day + EPOCH_DAYS) * DAY_MS


def seconds_to_ms(text):
    """A time in whole seconds since the epoch as milliseconds."""
    return int(str(text).strip()) * SECOND_MS


def read(lines):
    """Rows as dicts, and how many lines were skipped."""
    rows, skipped = [], 0
    for raw in lines:
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        parts = [p.strip() for p in raw.split(SEP)]
        if len(parts) != len(COLUMNS):
            skipped += 1
            continue
        rows.append(dict(zip(COLUMNS, parts)))
    return rows, skipped
'''

BODY = {
    "prices": '''

def apply_row(store, row):
    sku = normalize_sku(row["sku"])
    cents = to_cents(row["price"])
    item = store.skus.get(sku)
    if item is None:
        {unknown_action}
    item["price"] = cents
    return sku


def run(store, lines, now):
    """Set the price of every sku the file names; returns (skus changed, lines skipped, lines refused)."""
    rows, skipped = read(lines)
    changed, refused = [], 0
    for row in rows:
        try:
            changed.append(apply_row(store, row))
        except (ValueError, Refused):
            refused += 1
    return len(changed), skipped, refused


def price_list(store):
    """Each sku's price in whole cents, for the round trip check."""
    return {sku: item["price"] for sku, item in sorted(store.skus.items())}
''',
    "shipments": '''

def apply_row(store, row, now):
    sku = normalize_sku(row["sku"])
    if sku not in store.skus:
        {unknown_action}
    leaves = {leaves_expr}
    qty = int(row["qty"])
    if qty < 1:
        raise ValueError("bad quantity %r" % row["qty"])
    if leaves <= now:
        return None
    current = store.shipments.get(sku)
    if current is None or leaves < current["leaves_at"]:
        store.shipments[sku] = {"leaves_at": leaves, "qty": qty}
    return sku


def run(store, lines, now):
    """Record the next shipment of every sku the file names; returns (skus recorded, lines skipped, lines refused)."""
    rows, skipped = read(lines)
    recorded, refused = [], 0
    for row in rows:
        try:
            sku = apply_row(store, row, now)
        except (ValueError, Refused):
            refused += 1
            continue
        if sku is not None:
            recorded.append(sku)
    return len(recorded), skipped, refused


def hours_until(store, sku, now):
    """Whole hours until the sku's shipment leaves, or None."""
    shipment = store.shipments.get(sku)
    return None if shipment is None else (shipment["leaves_at"] - now) // HOUR_MS
''',
    "receipts": '''

def apply_row(store, row):
    sku = normalize_sku(row["sku"])
    if sku not in store.skus:
        {unknown_action}
    qty = int(row["qty"])
    if qty < 1:
        raise ValueError("bad quantity %r" % row["qty"])
    return sku, qty, to_cents(row["cost"])


def run(store, lines, now):
    """Total what the file says arrived, per sku; nothing is booked here. Returns (totals, lines skipped, refused)."""
    rows, skipped = read(lines)
    totals, refused = {}, 0
    for row in rows:
        try:
            sku, qty, cost = apply_row(store, row)
        except (ValueError, Refused):
            refused += 1
            continue
        got = totals.setdefault(sku, {"qty": 0, "cost": 0})
        got["qty"] += qty
        got["cost"] += qty * cost
    return totals, skipped, refused


def mismatches(store, totals, po_id):
    """The skus whose arrived quantity differs from what is outstanding on the purchase order."""
    po = store.pos.get(po_id)
    if po is None:
        return sorted(totals)
    want = {line["sku"]: line["qty"] - line["received"] for line in po["lines"]}
    return sorted(sku for sku in set(want) | set(totals) if want.get(sku, 0) != totals.get(sku, {}).get("qty", 0))
''',
}

TAIL = '''

class Tally:
    """What one run of this file did, for the nightly summary mail."""

    def __init__(self, supplier=SUPPLIER):
        self.supplier = supplier
        self.read = 0
        self.skipped = 0
        self.refused = 0
        self.done = 0

    def add(self, read=0, skipped=0, refused=0, done=0):
        self.read += read
        self.skipped += skipped
        self.refused += refused
        self.done += done
        return self

    def clean(self):
        """True when no line was skipped or refused."""
        return self.skipped == 0 and self.refused == 0

    def line(self):
        return "%s: %d read, %d done, %d skipped, %d refused" % (self.supplier, self.read, self.done, self.skipped,
                                                               self.refused)


def header_ok(lines):
    """The first non-comment line of the file names the supplier; a file that does not is for someone else."""
    for raw in lines:
        raw = raw.strip()
        if raw and not raw.startswith("#"):
            return raw.lower().startswith("supplier=" + SUPPLIER.lower())
    return False


def batches(lines, size):
    """The data lines of a file in lists of at most `size`, so a long file is not held in memory twice."""
    batch = []
    for raw in lines:
        raw = raw.strip()
        if not raw or raw.startswith("#") or raw.lower().startswith("supplier="):
            continue
        batch.append(raw)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def run_file(store, lines, now, size=500):
    """Run a whole file in batches and return its Tally; a file for another supplier is refused whole."""
    if not header_ok(lines):
        raise Refused(400, "this is not a %s file" % SUPPLIER)
    tally = Tally()
    for batch in batches(lines, size):
        result = run(store, batch, now)
        tally.add(read=len(batch), skipped=result[1], refused=result[2],
                  done=result[0] if isinstance(result[0], int) else len(result[0]))
    return tally
'''



HOOKS = {
    "shipments": (1, "allocator", '''

def hold_for(store, order_id, sku, qty, now):
    """Reserve `qty` units of one of this supplier's skus for an order; it becomes a backorder when none are free."""
    return allocator.reserve(store, order_id, [(normalize_sku(sku), qty)], now)[0]["id"]
'''),
    "receipts": (2, "receiving", '''

def book(store, po_id, totals, now):
    """Book what arrived against a purchase order, sku by sku; returns the order's state after the last receipt."""
    state = None
    for sku, got in sorted(totals.items()):
        state = receiving.receive(store, po_id, sku, got["qty"], now)
    return state
'''),
    "prices": (3, "invoicing", '''

def ship(store, customer, sku, qty):
    """Note `qty` units of a sku going to a customer at the price the store has today."""
    code = normalize_sku(sku)
    return store.record_shipment(customer, code, qty, store.skus[code]["price"])
'''),
}


COLUMN_SETS = {"prices": ["sku", "price", "currency"], "shipments": ["sku", "qty", "left"], "receipts": ["sku", "qty", "cost"]}


def render_feed(module, supplier, kind):
    rng = random.Random(zlib.crc32(module.encode()))
    leaves = rng.choice(['seconds_to_ms(row["left"])', 'day_to_ms(row["left"])'])
    action = 'raise Refused(404, "no sku %s" % sku)'
    columns = COLUMN_SETS[kind]
    text = COMMON.format(module=module, supplier=supplier, kind=kind, columns=",".join(columns), sep=rng.choice([",", ";", "|"]),
                         columns_t=repr(tuple(columns)), prefix=supplier[:3].upper() + "-",
                         epoch=rng.randrange(18000, 20500), change=HOOKS[kind][0], hook_module=HOOKS[kind][1])
    text += BODY[kind].replace("{unknown_action}", action).replace("{leaves_expr}", leaves)
    text += "#<<%d" % HOOKS[kind][0] + HOOKS[kind][2].rstrip("\n") + "\n#>>\n"
    text += TAIL
    if len(text) < 4000:
        raise SystemExit(f"{module} is only {len(text)} characters")
    return text


def main():
    out = HERE / "repo"
    shutil.rmtree(out, ignore_errors=True)
    files = {}
    for path in sorted(SRC.glob("*.py")):
        files[target(path.name)] = split(path.read_text(encoding="utf-8"))
    for rel, (states, new_at) in sorted(files.items()):
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(("\n".join(states[3]) + "\n").encode("utf-8"))
    shutil.copyfile(SRC / "SPEC.md", out / "SPEC.md")
    feeds = out / "stockroom" / "feeds"
    feeds.mkdir(parents=True, exist_ok=True)
    (feeds / "__init__.py").write_bytes(b'"""One module per supplier file the warehouse reads."""\n')
    for module, (supplier, kind) in sorted(FEEDS.items()):
        states, new_at = split(render_feed(module, supplier, kind))
        files[f"stockroom/feeds/{module}.py"] = (states, new_at)
        (feeds / f"{module}.py").write_bytes(("\n".join(states[3]) + "\n").encode("utf-8"))
    for n in (1, 2, 3):
        chunks = []
        for rel, (states, new_at) in sorted(files.items()):
            if states[n - 1] != states[n] or (new_at == n):
                chunks += diff_of(rel, states[n - 1], states[n], new_at == n)
        (out / f"change{n}.diff").write_bytes(("\n".join(chunks) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
