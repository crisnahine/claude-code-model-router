"""ellistone_receipts: reads Ellistone's receipts file into the store.

Each line is `sku,qty,cost` separated by `|`. A line that does not parse is skipped and counted; a line that parses but
names a sku the store has never seen is refused and counted.
"""
from .. import config
from .. import receiving
from ..errors import Refused

SUPPLIER = "Ellistone"
PREFIX = "ELL-"
SEP = "|"
COLUMNS = ('sku', 'qty', 'cost')
SECOND_MS = 1000
HOUR_MS = 60 * 60 * 1000
DAY_MS = 24 * HOUR_MS
EPOCH_DAYS = 18887      # days from 1970-01-01 to the file's day zero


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


def apply_row(store, row):
    sku = normalize_sku(row["sku"])
    if sku not in store.skus:
        raise Refused(404, "no sku %s" % sku)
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

def book(store, po_id, totals, now):
    """Book what arrived against a purchase order, sku by sku; returns the order's state after the last receipt."""
    state = None
    for sku, got in sorted(totals.items()):
        state = receiving.receive(store, po_id, sku, got["qty"], now)
    return state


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
