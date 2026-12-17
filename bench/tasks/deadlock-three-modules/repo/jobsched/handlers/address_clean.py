"""address_clean: Normalizes address lines so the duplicate check can match them.

A job of this kind carries `rows` (each {"key", "at", "n"}), a `width` and a `label`. `run` checks them, works the rows
out and returns a small summary; a payload that fails the check is Fatal, since running it again can't change that.
"""
from ..errors import Fatal, Retry

KIND = "address_clean"
SAMPLE = {'rows': [{'key': 'sven-2', 'at': 1023, 'n': 14}, {'key': 'toby-2', 'at': 1063, 'n': 65}, {'key': 'lena-3', 'at': 1082, 'n': 18}, {'key': 'dov-1', 'at': 1127, 'n': 4}, {'key': 'rafa-2', 'at': 1174, 'n': 43}, {'key': 'ines-3', 'at': 1207, 'n': 12}, {'key': 'lena-1', 'at': 1237, 'n': 36}, {'key': 'rafa-3', 'at': 1280, 'n': 60}, {'key': 'dov-3', 'at': 1303, 'n': 43}, {'key': 'ines-1', 'at': 1358, 'n': 39}, {'key': 'pia-3', 'at': 1380, 'n': 32}, {'key': 'pia-1', 'at': 1428, 'n': 19}], 'width': 900, 'label': 'run 872', 'percent': 15}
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
    result["peaks"] = peaks(rows, data["width"] % 5 + 2)
    result["spread"] = spread(rows)
    return result
