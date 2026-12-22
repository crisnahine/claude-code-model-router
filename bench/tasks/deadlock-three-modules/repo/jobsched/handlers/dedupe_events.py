"""dedupe_events: Drops repeated events from an incoming batch before they are counted.

A job of this kind carries `rows` (each {"key", "at", "n"}), a `width` and a `label`. `run` checks them, works the rows
out and returns a small summary; a payload that fails the check is Fatal, since running it again can't change that.
"""
from ..errors import Fatal, Retry

KIND = "dedupe_events"
SAMPLE = {'rows': [{'key': 'quin-3', 'at': 1005, 'n': 83}, {'key': 'ines-1', 'at': 1049, 'n': 24}, {'key': 'sven-1', 'at': 1099, 'n': 39}, {'key': 'quin-3', 'at': 1116, 'n': 37}, {'key': 'toby-2', 'at': 1167, 'n': 54}, {'key': 'tess-1', 'at': 1186, 'n': 64}, {'key': 'mira-3', 'at': 1239, 'n': 86}, {'key': 'sven-2', 'at': 1270, 'n': 12}, {'key': 'lena-1', 'at': 1298, 'n': 32}, {'key': 'pia-3', 'at': 1361, 'n': 81}, {'key': 'kai-2', 'at': 1390, 'n': 36}, {'key': 'oren-2', 'at': 1417, 'n': 81}, {'key': 'toby-1', 'at': 1445, 'n': 55}], 'width': 300, 'label': 'run 586', 'percent': 15}
FIELDS = {"rows": ("rows", 0, 60), "width": ("int", 1, 86400), "label": ("str", 1, 40), "percent": ("int", 0, 90)}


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
        out.append({"key": key, "at": int(row["at"]), "n": int(row["n"])})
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
    rows = dedupe(normalize(rows))
    result["kept"] = len(rows)
    result["plan"] = plan(rows, data["width"] % 4 + 2)
    result["heaviest"] = (heaviest(rows) or {}).get("key")
    groups = rollup(rows, data["width"])
    result["groups"] = len(groups)
    result["busiest"] = [g["key"] for g in busiest(groups, 3)]
    return result
