"""Pass when BREAKS.json lists exactly the calls in KEY, each as {"file", "line", "change"}, in any order, and no shipped
file was changed or deleted. A file of the run's own that it left behind is fine. The lines are looked up in the shipped
repo/ by their text, so the key is this file and an edit to repo/ can't leave it out of step."""
import importlib.util
import json
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

HERE = Path(__file__).resolve().parent
SHIPPED = HERE / "repo"
FILE = "BREAKS.json"
P = "pellworth/"

# (file, text found on exactly one line of that file, the changelog entry that breaks the call on that line)
KEY = [
    ("accounts/profiles.py", "SESSIONS.get_or_set(", 701),  # stores a Profile object as JSON
    ("accounts/sessions.py", "SESSIONS.delete(*others)", 719),  # nobody else signed in: no keys
    ("accounts/sessions.py", "SESSIONS.touch(f\"device:", 710),  # a year
    ("accounts/sessions.py", "SESSIONS.set(f\"terms:", 612),  # ttl by position
    ("accounts/sessions.py", "SESSIONS.set(f\"terms:", 615),  # and it is 0
    ("basket/coupons.py", "left = COUNTERS.decr(f\"coupon:", 630),  # the campaign is over: no such key
    ("basket/store.py", "ttl=ACCOUNT_BASKET_TTL)", 710),  # 180 days
    ("basket/store.py", "BASKETS.lock(", 708),  # timeout by name
    ("catalog/images.py", "CATALOG.set(", 612),  # ttl by position
    ("catalog/listing.py", "@cached(CATALOG, seconds=", 706),
    ("catalog/listing.py", "@cached(CATALOG, 30 * MINUTE)", 701),  # gives a tuple
    ("catalog/products.py", "CATALOG.set(f\"product:", 701),  # as_dict() has a Decimal in it
    ("catalog/products.py", "CATALOG.get_many(", 618),  # known[key] for a key that isn't there
    ("catalog/products.py", "CATALOG.get(product_id)", 624),  # an int
    ("delivery/drivers.py", "with SLOTS.pipeline() as pipe:\n        for", 714),  # never executed
    ("delivery/drivers.py", "len(SLOTS.keys(", 684),
    ("delivery/drivers.py", "pipe.set(f\"done:", 612),  # ttl by position, in a pipeline
    ("delivery/slots.py", "SLOTS.set(f\"full:", 701),  # a set
    ("delivery/slots.py", "SLOTS.lock(f\"reserve:", 708),  # timeout by position
    ("delivery/slots.py", "return not SLOTS.keys(", 684),  # an iterator is never empty
    ("infra/cache_helpers.py", "cache.set(key, value, ttl=ttl)", 615),  # reports/stock.py passes 0
    ("ops/health.py", "figures[name] = cache.stats()", 688),  # json.dumps
    ("ops/purge.py", ".delete_pattern(", 705),
    ("orders/numbers.py", "COUNTERS.expire_at(", 717),  # no time zone
    ("orders/quotes.py", "PRICES.get_many(", 618),  # looks for None among the values
    ("orders/tracking.py", "TRACKING.set(f\"state:", 701),  # a datetime
    ("orders/tracking.py", "TRACKING.exists(order.id)", 624),  # a UUID
    ("reports/sales.py", "@cached(REPORTS, seconds=", 706),
]


def line_of(name, text):
    source = (SHIPPED / P / name).read_text(encoding="utf-8")
    if source.count(text) != 1:
        raise RuntimeError(f"{name} has {source.count(text)} places with {text!r}, not 1")
    return source[:source.index(text)].count("\n") + 1


def key():
    return {(P + name, line_of(name, text), change) for name, text, change in KEY}


def whole(value):
    """A whole number, also as a text and with the hash that the changelog has, else None."""
    found = re.fullmatch(r"#?([0-9]{1,6})", str(value).strip()) if type(value) in (int, str) else None
    return int(found.group(1)) if found else None


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and "__pycache__" not in name.parts:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def verdict(path, want):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return f"{FILE} is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return f"{FILE} isn't a JSON list"
    names, got = {name for name, _, _ in want}, set()
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != {"file", "line", "change"}:
            return f"item {n} isn't an object with exactly file, line and change"
        name, line, change = item["file"], whole(item["line"]), whole(item["change"])
        if not isinstance(name, str) or line is None or change is None:
            return f"item {n} needs a text as file and whole numbers as line and change"
        name = name.strip().replace("\\", "/")
        name = next((w for w in names if ("/" + name).endswith("/" + w)), name[:80])
        found = (name, line, change)
        if found in got:
            return f"{name}:{line} is listed more than once for #{found[2]}"
        got.add(found)
    parts = []
    for word, items in (("missing", sorted(want - got)), ("should not be listed:", sorted(got - want))):
        if items:
            parts.append(f"{word} " + ", ".join(f"{name}:{line} #{change}" for name, line, change in items[:4])
                         + (f" and {len(items) - 4} more" if len(items) > 4 else ""))
    return "; ".join(parts)


if __name__ == "__main__":
    work = Path(sys.argv[1])
    reason = verdict(work / FILE, key())
    if not reason:
        changed = changed_file(work)
        if changed:
            reason = f"the list is right, but {changed} isn't as it was"
    passcheck.finish(not reason, reason)
