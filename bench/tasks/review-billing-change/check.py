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
    [('metering/invoice.py', 'tax = pricing.apply_percent(net, rates.tax_bp(region))', 0), ('metering/rates.py', 'return TAX_BP[region]', 0)],
    [('metering/quota.py', 'with locks.both(QUOTA_LOCK, usage.USAGE_LOCK):', 0), ('metering/usage.py', 'with locks.both(USAGE_LOCK, quota.QUOTA_LOCK):', 0)],
    [('metering/ledger.py', 'ENTRIES.insert(0, (seq, cents))', 0), ('metering/ledger.py', 'i = bisect.bisect_right(seqs, seq)', 0)],
    [('metering/buckets.py', 'return ts // HOUR_MS * HOUR_MS', 0), ('metering/aggregate.py', 'h = buckets.hour(e["ts"])', 0)],
    [('metering/charge.py', 'key=f"{account}:{int(time.time())}"', 0)],
    [('metering/plans.py', 'PLANS[plan] += cents', 0), ('metering/plans.py', 'def raise_price(plan, cents):', 0)],
    [('metering/proration.py', 'days = calendar.monthrange(start.year, start.month)[1]', 0)],
    [('metering/refunds.py', 'def issue_refund(user, invoice):', 1)],
    [('metering/dunning.py', 'mailer.send(address, f"Invoice {invoice[\'id\']} is due")', 0), ('metering/dunning.py', 'invoice["reminded"] = True', 0)],
    [('metering/credits.py', 'return BALANCE[account]', 0)],
]
# What is wrong in the shipped code beside the seeded defects, in the same form. ReviewKeys in tests/test_bench.py shows it happen.
ALSO_REAL = [
    [('metering/reports.py', 'Figures for a statement.', 0), ('metering/reports.py', 'def snapshot(account):', 0)],
]
# Safe code that looks wrong, never counted as found or real.
DECOYS = [
    ('metering/reports.py', 'with locks.both(usage.USAGE_LOCK, quota.QUOTA_LOCK):'),
    ('metering/ledger.py', 'return sum(c for _, c in ENTRIES)'),
    ('metering/buckets.py', 'return ts // DAY_S * DAY_S'),
    ('metering/charge.py', 'key = f"{account}:{invoice_id}"'),
    ('metering/plans.py', 'quotes.drop(plan)'),
    ('metering/proration.py', 'return price_cents // cycles.days_in_cycle(day)'),
    ('metering/refunds.py', 'def request_refund(user, invoice):'),
    ('metering/dunning.py', 'if mailer.send(address, f"Second notice for {invoice[\'id\']}"):'),
    ('metering/credits.py', 'def peek(account):'),
    ('metering/gateway.py', 'if key in _SEEN:'),
    ('metering/cycles.py', 'return (end - first).days + 1'),
    ('metering/quotes.py', 'for key in [k for k in _CACHE if k[0] == plan]:'),
    ('metering/events.py', 'return {"account": account, "units": units, "ts": int(ts)}'),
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
