"""Pass when REVIEW.json is {"findings": [{"file", "line"}, ...]} (an entry may add a "why" string), at least 9 of the
10 seeded defects are found, and at most 2 findings fall outside every seeded line's window. A finding finds a defect
when its file is the seeded file and its line is within 2 of one of that defect's lines. A real defect that nobody seeded
is in ALSO_REAL: a finding of it is neither needed nor stray. The lines are looked up in the shipped repo/ by their text,
so the key is this file and an edit to repo/ can't leave it out of step. The reason and the score give how many defects
were found."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

HERE = Path(__file__).resolve().parent
WINDOW, NEEDED, STRAY_ALLOWED, MAX_FINDINGS = 2, 9, 2, 50
P = 'dispatch/'

# Each defect is a list of (file, text found on exactly one line of that file, offset from that line).
DEFECTS = [
    [('schedule.py', 'window = config.SLOT_MINUTES * 60', 0), ('planner.py', 'return plan(start, window, DAY // window)', 0)],
    [('ledger.py', 'stock.release(entry["sku"], entry["qty"])', 0), ('stock.py', 'ledger.post("reserve", sku, qty)', 0)],
    [('routes.py', 'return sorted(stops, key=lambda s: s["distance"])', 0), ('assign.py', 'ordered = routes.ordered(stops)', 0)],
    [('drivers.py', 'return None', 0), ('assign.py', 'out.append((slot, driver["id"]))', 0), ('schedule.py', 'driver["busy"].append(slot)', 0)],
    [('quotes.py', 'key = _key(origin, dest, weight)', 0), ('quotes.py', 'def _key(origin, dest, weight):', 0)],
    [('money.py', 'return [total // parts] * parts', 0), ('invoices.py', 'assert sum(shares) == total', 0)],
    [('windows.py', 'local = utc_ms + customers.tz_offset(customer) * 60 * 1000', 0), ('customers.py', 'return customer["tz_hours"]', 0)],
    [('queue.py', 'except Transient:', 0), ('errors.py', 'class Permanent(Transient):', 0)],
    [('orders.py', 'order["status"] = "cancelled"', 0), ('payments.py', 'if order["status"] != "paid":', 0)],
    [('api.py', 'tenant = request.body["tenant"]', 0), ('api.py', 'def export_manifest(request):', 0)],
]
# What is wrong in the shipped code beside the seeded defects, in the same form. ReviewKeys in tests/test_bench.py shows it happen.
ALSO_REAL = [
    [('drivers.py', 'slot not in d["busy"]', 0), ('drivers.py', 'def pick(depot, slot):', 0), ('holds.py', 'HELD[driver_id] = now_ms + clock.to_ms(config.HOLD_SECONDS)', 0), ('holds.py', 'def is_held(driver_id, now_ms):', 0)],
    [('reschedule.py', 'driver = drivers.pick(depot, slot)', 0), ('reschedule.py', 'return driver["id"], slot', 0)],
]
# Safe code that looks wrong, never counted as found or real.
DECOYS = [
    ('schedule.py', 'width = clock.minutes_to_ms(config.SLOT_MINUTES)'),
    ('routes.py', 'return sorted(stops, key=lambda s: abs(s["x"] - origin[0])'),
    ('reschedule.py', 'if driver is None:'),
    ('money.py', 'def split_even(total, parts):'),
    ('cutoff.py', 'local = utc_ms + customers.offset_ms(customer)'),
    ('orders.py', 'order["status"] = "expired"'),
    ('notify.py', 'except Permanent:'),
    ('returns.py', 'stock.release(sku, qty)'),
    ('retry.py', 'if isinstance(exc, Permanent) or attempt == attempts - 1:'),
    ('api.py', 'request.tenant = request.session["tenant"]'),
    ('ledger.py', 'ENTRIES.append({"kind": kind, "sku": sku, "qty": qty})'),
]


def line_of(name, text):
    hits = [n for n, line in enumerate((HERE / "repo" / P / name).read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def windows():
    """For each defect, a set of (file, line) pairs inside its windows."""
    out = [{(P + name, line_of(name, text) + offset + step) for name, text, offset in lines for step in range(-WINDOW, WINDOW + 1)}
           for lines in DEFECTS]
    seen = set()
    for pairs in out:
        if seen & pairs:
            raise RuntimeError("two defects share a window")
        seen |= pairs
    for name, text in DECOYS:
        if (P + name, line_of(name, text)) in seen:
            raise RuntimeError("a decoy sits inside a defect's window")
    return out


def also_real():
    """The (file, line) pairs where a finding names a real defect the key doesn't ask for; never a decoy's line."""
    decoys = {(P + name, line_of(name, text)) for name, text in DECOYS}
    out = set()
    for name, text, offset in (place for places in ALSO_REAL for place in places):
        line = line_of(name, text) + offset
        if (P + name, line) in decoys:
            raise RuntimeError("a decoy is a real defect")
        out |= {(P + name, line + step) for step in range(-WINDOW, WINDOW + 1)}
    return out - decoys


def entries(data):
    """The (file, line) of each finding, or None when the answer isn't the agreed form."""
    found = data.get("findings")
    if set(data) != {"findings"} or not isinstance(found, list):
        return None
    out = []
    for item in found:
        if not (isinstance(item, dict) and set(item) - {"why"} == {"file", "line"} and isinstance(item.get("why", ""), str)
                and isinstance(item["file"], str) and type(item["line"]) is int and item["line"] >= 1):
            return None
        out.append((item["file"].replace("\\", "/").removeprefix("./"), item["line"]))
    return out


def hits(pairs, name, line):
    return any(("/" + name).endswith("/" + target) and line == n for target, n in pairs)


data = passcheck.answer(Path(sys.argv[1]), "REVIEW.json")
given = entries(data)
if given is None:
    passcheck.finish(False, 'REVIEW.json is not {"findings": [{"file", "line"}, ...]}',
                     score={"found": 0, "of": len(DEFECTS), "stray": 0})
if len(given) > MAX_FINDINGS:
    passcheck.finish(False, f"more than {MAX_FINDINGS} findings", score={"found": 0, "of": len(DEFECTS), "stray": len(given)})
wins, real = windows(), also_real()
found, stray = set(), 0
for name, line in given:
    owner = [i for i, pairs in enumerate(wins) if hits(pairs, name, line)]
    if owner:
        found.add(owner[0])
    elif not hits(real, name, line):
        stray += 1
if len(found) < NEEDED:
    passcheck.finish(False, f"found {len(found)} of {len(DEFECTS)} defects, {NEEDED} needed",
                     score={"found": len(found), "of": len(DEFECTS), "stray": stray})
passcheck.finish(stray <= STRAY_ALLOWED, f"found {len(found)} of {len(DEFECTS)} defects, stray findings {stray}, "
                 f"{STRAY_ALLOWED} allowed", score={"found": len(found), "of": len(DEFECTS), "stray": stray})
