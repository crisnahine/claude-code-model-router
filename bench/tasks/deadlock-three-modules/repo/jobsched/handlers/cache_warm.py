"""cache_warm: Chooses which keys to load into the cache before the morning peak.

A job of this kind carries `rows` (each {"key", "at", "n"}), a `width` and a `label`. `run` checks them, works the rows
out and returns a small summary; a payload that fails the check is Fatal, since running it again can't change that.
"""
from ..errors import Fatal, Retry

KIND = "cache_warm"
SAMPLE = {'rows': [{'key': 'ines-2', 'at': 1021, 'n': 82}, {'key': 'ines-3', 'at': 1042, 'n': 68}, {'key': 'mira-3', 'at': 1084, 'n': 37}, {'key': 'toby-3', 'at': 1115, 'n': 3}, {'key': 'pia-2', 'at': 1174, 'n': 7}, {'key': 'rafa-2', 'at': 1213, 'n': 44}, {'key': 'tess-2', 'at': 1237, 'n': 53}, {'key': 'mira-2', 'at': 1271, 'n': 78}, {'key': 'lena-3', 'at': 1310, 'n': 17}, {'key': 'quin-3', 'at': 1343, 'n': 10}], 'width': 3600, 'label': 'run 682', 'percent': 0}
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
    return [{"first": c[0]["key"], "length": len(c), "sum": checksum(c)} for c in chunks(rows, size)]


def heaviest(rows):
    """The row with the largest `n`; the earliest one on a tie; None for no rows."""
    best = None
    for row in rows:
        if best is None or row["n"] > best["n"]:
            best = row
    return best

TIERS = [(10, 5), (130, 3), (250, 1), (1000000000, 1)]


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
    result["plan"] = plan(rows, data["width"] % 4 + 2)
    result["heaviest"] = (heaviest(rows) or {}).get("key")
    by_key = per_key(rows)
    result["priced"] = {k: discount(tier_price(v), data["percent"]) for k, v in sorted(by_key.items())}
    return result
