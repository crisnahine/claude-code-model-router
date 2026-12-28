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
NEEDED, STRAY_ALLOWED, MAX_FINDINGS = 9, 2, 50

# Each defect is a list of (file, text found on exactly one line of that file, offset from that line).
DEFECTS = [
    [('dispatch/schedule.py', 'window = config.SLOT_MINUTES * 60', 0), ('dispatch/planner.py', 'return plan(start, window, DAY // window)', 0)],
    [('dispatch/ledger.py', 'stock.release(entry["sku"], entry["qty"])', 0), ('dispatch/stock.py', 'ledger.post("reserve", sku, qty)', 0)],
    [('dispatch/routes.py', 'return sorted(stops, key=lambda s: s["distance"])', 0), ('dispatch/assign.py', 'ordered = routes.ordered(stops)', 0)],
    [('dispatch/drivers.py', 'return None', 0), ('dispatch/assign.py', 'out.append((slot, driver["id"]))', 0), ('dispatch/schedule.py', 'driver["busy"].append(slot)', 0)],
    [('dispatch/quotes.py', 'key = _key(origin, dest, weight)', 0), ('dispatch/quotes.py', 'def _key(origin, dest, weight):', 0)],
    [('dispatch/money.py', 'return [total // parts] * parts', 0), ('dispatch/invoices.py', 'assert sum(shares) == total', 0)],
    [('dispatch/windows.py', 'local = utc_ms + customers.tz_offset(customer) * 60 * 1000', 0), ('dispatch/customers.py', 'return customer["tz_hours"]', 0)],
    [('dispatch/queue.py', 'except Transient:', 0), ('dispatch/errors.py', 'class Permanent(Transient):', 0)],
    [('dispatch/orders.py', 'order["status"] = "cancelled"', 0), ('dispatch/payments.py', 'if order["status"] != "paid":', 0)],
    [('dispatch/api.py', 'tenant = request.body["tenant"]', 0), ('dispatch/api.py', 'def export_manifest(request):', 0)],
]
# What is wrong in the shipped code beside the seeded defects, in the same form. ReviewKeys in tests/test_bench.py shows it happen.
ALSO_REAL = [
    [('dispatch/drivers.py', 'slot not in d["busy"]', 0), ('dispatch/drivers.py', 'def pick(depot, slot):', 0), ('dispatch/holds.py', 'HELD[driver_id] = now_ms + clock.to_ms(config.HOLD_SECONDS)', 0), ('dispatch/holds.py', 'def is_held(driver_id, now_ms):', 0)],
    [('dispatch/reschedule.py', 'driver = drivers.pick(depot, slot)', 0), ('dispatch/reschedule.py', 'return driver["id"], slot', 0)],
]
# Safe code that looks wrong, never counted as found or real.
DECOYS = [
    ('dispatch/schedule.py', 'width = clock.minutes_to_ms(config.SLOT_MINUTES)'),
    ('dispatch/routes.py', 'return sorted(stops, key=lambda s: abs(s["x"] - origin[0])'),
    ('dispatch/reschedule.py', 'if driver is None:'),
    ('dispatch/money.py', 'def split_even(total, parts):'),
    ('dispatch/cutoff.py', 'local = utc_ms + customers.offset_ms(customer)'),
    ('dispatch/orders.py', 'order["status"] = "expired"'),
    ('dispatch/notify.py', 'except Permanent:'),
    ('dispatch/returns.py', 'stock.release(sku, qty)'),
    ('dispatch/retry.py', 'if isinstance(exc, Permanent) or attempt == attempts - 1:'),
    ('dispatch/api.py', 'request.tenant = request.session["tenant"]'),
    ('dispatch/ledger.py', 'ENTRIES.append({"kind": kind, "sku": sku, "qty": qty})'),
]


def main(work):
    total, given = len(DEFECTS), passcheck.findings(work)
    if given is None:
        passcheck.finish(False, 'REVIEW.json is not {"findings": [{"file", "line"}, ...]}', {"found": 0, "of": total, "stray": 0})
    if len(given) > MAX_FINDINGS:
        passcheck.finish(False, f"more than {MAX_FINDINGS} findings", {"found": 0, "of": total, "stray": len(given)})
    found, stray = passcheck.match(given, HERE / "repo", DEFECTS, ALSO_REAL, DECOYS)
    score = {"found": found, "of": total, "stray": stray}
    if found < NEEDED:
        passcheck.finish(False, f"found {found} of {total} defects, {NEEDED} needed", score)
    passcheck.finish(stray <= STRAY_ALLOWED, f"found {found} of {total} defects, stray findings {stray}, {STRAY_ALLOWED} allowed", score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
