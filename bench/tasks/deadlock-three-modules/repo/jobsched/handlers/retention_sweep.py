"""retention_sweep: Picks the records old enough to leave the hot store.

A job of this kind carries `rows` (each {"key", "at", "n"}), a `width` and a `label`. `run` checks them, works the rows
out and returns a small summary; a payload that fails the check is Fatal, since running it again can't change that.
"""
from ..errors import Fatal, Retry

KIND = "retention_sweep"
SAMPLE = {'rows': [{'key': 'sven-3', 'at': 1005, 'n': 13}, {'key': 'mira-3', 'at': 1056, 'n': 87}, {'key': 'dov-2', 'at': 1086, 'n': 16}, {'key': 'rafa-1', 'at': 1127, 'n': 73}, {'key': 'pia-1', 'at': 1161, 'n': 87}, {'key': 'mira-2', 'at': 1188, 'n': 51}, {'key': 'rafa-1', 'at': 1237, 'n': 24}, {'key': 'lena-2', 'at': 1259, 'n': 25}, {'key': 'pia-3', 'at': 1301, 'n': 64}], 'width': 3600, 'label': 'run 655', 'percent': 0}
FIELDS = {"rows": ("rows", 0, 60), "width": ("int", 1, 86400), "label": ("str", 1, 40), "percent": ("int", 0, 90)}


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

TIERS = [(25, 5), (65, 4), (105, 2), (1000000000, 1)]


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
    out = {}
    for row in rows:
        out[row["key"]] = out.get(row["key"], 0) + row["n"]
    return out


def bucket(stamp, width):
    """The start of the `width`-second bucket that holds `stamp`."""
    return stamp - stamp % width


def rollup(rows, width):
    """One row per (key, bucket): the count and the sum of `n`, in key then bucket order."""
    out = {}
    for row in rows:
        slot = (row["key"], bucket(row["at"], width))
        count, total = out.get(slot, (0, 0))
        out[slot] = (count + 1, total + row["n"])
    return [{"key": k, "bucket": b, "count": c, "sum": s} for (k, b), (c, s) in sorted(out.items())]


def busiest(groups, limit):
    """The `limit` groups with the largest sum; ties keep their key order."""
    ranked = sorted(groups, key=lambda g: (-g["sum"], g["key"], g["bucket"]))
    return ranked[:limit]


def share(groups):
    """Each group's part of the total sum, in thousandths, rounded down."""
    total = sum(g["sum"] for g in groups) or 1
    return {"%s@%d" % (g["key"], g["bucket"]): g["sum"] * 1000 // total for g in groups}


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
            if not isinstance(row, dict) or set(row) != {"key", "at", "n"}:
                raise Fatal("%s: every row needs exactly key, at and n" % KIND)
    return value


def clean(payload):
    """The payload's fields, each checked against FIELDS."""
    return {name: _field(payload, name, *spec) for name, spec in FIELDS.items()}


def run(sched, job):
    data = clean(job["payload"])
    rows = data["rows"]
    result = {"kind": KIND, "label": data["label"].strip(), "rows": len(rows)}
    result["peaks"] = peaks(rows, data["width"] % 5 + 2)
    result["spread"] = spread(rows)
    by_key = per_key(rows)
    result["priced"] = {k: discount(tier_price(v), data["percent"]) for k, v in sorted(by_key.items())}
    groups = rollup(rows, data["width"])
    result["groups"] = len(groups)
    result["busiest"] = [g["key"] for g in busiest(groups, 3)]
    return result
