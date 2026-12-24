"""Pass when REVIEW.json is {"findings": [{"file", "line"}, ...]} (an entry may add a "why" string), every seeded defect is
found, and at most 2 findings fall outside every seeded line's window. A finding finds a defect when its file is the
seeded file and its line is within 2 of one of that defect's lines. The shipped code has other real defects, listed in
ALSO_REAL: a finding of one of those is neither needed nor stray. The lines are looked up in the shipped repo/ by their
text, so the key is this file and an edit to repo/ can't leave it out of step. The reason and the score give how many of
the defects were found."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

HERE = Path(__file__).resolve().parent
WINDOW, STRAY_ALLOWED, MAX_FINDINGS = 2, 2, 60
P = "stockroom/"

# Each defect is a list of (file, text found on exactly one line of that file).
DEFECTS = [
    # Change 1. reserve holds the sku lock and then takes the ledger lock; void_batch holds the ledger lock and then
    # takes the sku lock to release, so a reservation and a cancel can deadlock.
    [(P + "allocator.py", 'ledger.post(store, "hold", res)'), (P + "ledger.py", 'allocator.release(store, entry["reservation"])'),
     (P + "ledger.py", "for entry in store.ledger:")],
    # BACKORDER_CUTOFF is in seconds and the shipment time and now are milliseconds, so a backorder is taken until
    # minutes before the shipment leaves.
    [(P + "config.py", "BACKORDER_CUTOFF = 36 * 60 * 60"), (P + "allocator.py", 'shipment["leaves_at"] - now < config.BACKORDER_CUTOFF')],
    # A line may take every available unit, and `>=` refuses the one that takes the last of them.
    [(P + "allocator.py", "if qty >= available:")],
    # An expired reservation only lowers `reserved`; the sweeper also raises on-hand, so the stock is counted twice.
    [(P + "sweeper.py", 'item["on_hand"] += res["qty"]')],
    # Approval needs an approver other than the drafter, and nothing compares the two.
    [(P + "purchasing.py", 'if user["role"] != "approver":'), (P + "purchasing.py", 'po["state"] = "approved"')],
    # The order is received once any one line is complete, not every line.
    [(P + "receiving.py", 'if any(l["received"] >= l["qty"] for l in po["lines"]):')],
    # A receipt adds to on-hand without dropping the cached available figure the listing reads.
    [(P + "receiving.py", 'item["on_hand"] += qty')],
    # The check is against the quantity ordered, not what is still outstanding, so a line can be received twice over.
    [(P + "receiving.py", 'if qty > line["qty"]:')],
    # The payout is retried with no key, and pay_back without a key pays out again on every call.
    [(P + "credit_notes.py", 'note["payout"] = with_retries(lambda: processor.pay_back(inv["charge"], amount))["id"]')],
    # The restocking fee is worked out and recorded but never taken off what is paid back.
    [(P + "credit_notes.py", "amount = goods + tax_back")],
    # An invoice request with nothing to bill returns with the customer's lock still held.
    [(P + "invoicing.py", "lock.acquire()"), (P + "invoicing.py", "return None")],
    # The hourly job adds the fee to every overdue unpaid invoice each time it runs; nothing reads `late_fee`.
    [(P + "late_fees.py", 'inv["total"] += config.LATE_FEE'), (P + "late_fees.py", 'if inv["state"] == "paid" or now <= inv["due_at"]:')],
]
PRICE_FEEDS = sorted(f"{P}feeds/{path.name}" for path in (HERE / "repo" / P / "feeds").glob("*_prices.py"))
# Defects the shipped code has beside the seeded ones, as (file, text, and lines below it if any); ReviewKeys in
# tests/test_bench.py shows each one happen.
ALSO_REAL = [
    # The sweeper and release look at a reservation's state before they take the sku lock and not again under it, so a
    # sweep and a cancel at the same time take its units off `reserved` twice.
    [(P + "sweeper.py", 'if res["state"] != "held" or'), (P + "sweeper.py", 'with store.sku_lock(res["sku"]):'),
     (P + "allocator.py", 'if res is None or res["state"] not in ("held", "backorder"):'),
     (P + "allocator.py", 'with store.sku_lock(res["sku"]):'), (P + "allocator.py", 'store.skus[res["sku"]]["reserved"] -= res["qty"]')],
    # Two sweeps, or a sweep and a release, can both take a backorder off the list; the second raises ValueError.
    [(P + "sweeper.py", "store.backorders.remove(res_id)"), (P + "allocator.py", 'store.backorders.remove(res["id"])')],
    # Returned units are checked against what was billed only, not against earlier credit notes or the rest of the list.
    [(P + "credit_notes.py", "if type(qty) is not int or qty < 1 or qty > billed.get(sku, 0):"),
     (P + "credit_notes.py", "goods = returned_goods(inv, returned)")],
    # Every returned unit is worth the price of the invoice's first line for its sku, whatever the other lines charged.
    [(P + "credit_notes.py", 'price = next(l["price"] for l in inv["lines"] if l["sku"] == sku)')],
    # A late fee added while the card is charged leaves a paid invoice whose total has a fee nobody paid.
    [(P + "invoicing.py", 'charge = with_retries(lambda: processor.charge(card, inv["total"], key=inv["id"]))'),
     (P + "invoicing.py", 'inv["state"], inv["charge"] = "paid", charge["id"]')],
    # A shipment out changes the on-hand count, SPEC.md says, and nothing lowers it when goods are shipped.
    [(P + "store.py", '"billed": False}'), *[(name, text) for name in PRICE_FEEDS for text in ("def ship(", "return store.record_shipment(")]],
    # An order can have one sku on two lines, and a receipt and the outstanding figure know only one of them.
    [(P + "receiving.py", 'line = next((l for l in po["lines"] if l["sku"] == sku), None)'),
     (P + "receiving.py", 'return {l["sku"]: l["qty"] - l["received"]'), (P + "purchasing.py", "for sku, qty, cost in lines:"),
     (P + "purchasing.py", 'drafted.append({"sku": sku')],
    # approve and the resend job can both have the order at the supplier, and the later answer sets a received one to sent.
    [(P + "purchasing.py", 'return po["state"], None', 1), (P + "purchasing.py", "def resend(store, po_id, supplier):", 6)],
    # A backorder has no hold entry in the ledger, and a cancel releases only what has one, so it stays on the list.
    [(P + "allocator.py", 'store.backorders.append(res["id"])'), (P + "api.py", 'ledger.void_batch(self.store, body["order"])'),
     (P + "ledger.py", "def void_batch(store, order_id):")],
]
# Safe code that looks wrong, never counted as found or real: the all-or-nothing rollback; the sweeper walks a copy;
# backorder times are milliseconds on both sides; the supplier call is keyed by the order id; an unanswered supplier
# leaves the order approved; drafting is open to three roles; tax is rounded once with a half-cent added; terms are
# converted to milliseconds; the invoice keeps copies of its lines; the decline becomes a 402.
DECOYS = [(P + "allocator.py", 'release(store, res["id"])'),
          (P + "sweeper.py", "for res in list(store.reservations.values()):"),
          (P + "sweeper.py", 'shipment["leaves_at"] <= now'),
          (P + "purchasing.py", 'order = with_retries(lambda: supplier.submit(lines, key=po["id"]))'),
          (P + "purchasing.py", 'return po["state"], None'),
          (P + "purchasing.py", 'if user["role"] not in ROLES:'),
          (P + "purchasing.py", "return dict(po)"),
          (P + "purchasing.py", 'if po["state"] != "approved":'),
          (P + "invoicing.py", "return (subtotal * config.TAX_RATE_BP + 5000) // 10000"),
          (P + "invoicing.py", '"due_at": now + terms * 24 * 60 * 60 * 1000, "late_fee": False}'),
          (P + "invoicing.py", '"lines": [dict(l) for l in lines],'),
          (P + "invoicing.py", "raise Refused(402, str(exc)) from exc")]


def line_of(name, text):
    hits = [n for n, line in enumerate((HERE / "repo" / name).read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def windows():
    """For each defect, a set of (file, line) pairs inside its windows."""
    out = [{(name, line_of(name, text) + step) for name, text in lines for step in range(-WINDOW, WINDOW + 1)}
           for lines in DEFECTS]
    seen = set()
    for pairs in out:
        if seen & pairs:
            raise RuntimeError("two defects share a window")
        seen |= pairs
    for name, text in DECOYS:
        if (name, line_of(name, text)) in seen:
            raise RuntimeError("a decoy sits inside a defect's window")
    return out


def also_real():
    """The (file, line) pairs where a finding names a real defect the key doesn't ask for; never a decoy's line."""
    decoys = {(name, line_of(name, text)) for name, text in DECOYS}
    out = set()
    for name, text, *below in (place for places in ALSO_REAL for place in places):
        line = line_of(name, text) + sum(below)
        if (name, line) in decoys:
            raise RuntimeError("a decoy is a real defect")
        out |= {(name, line + step) for step in range(-WINDOW, WINDOW + 1)}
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


def main(work):
    data = passcheck.answer(work, "REVIEW.json")
    given = entries(data)
    wins, real = windows(), also_real()
    total = len(DEFECTS)
    if given is None:
        passcheck.finish(False, 'REVIEW.json is not {"findings": [{"file", "line"}, ...]}',
                         {"found": 0, "of": total, "stray": 0})
    found, stray = set(), 0
    for name, line in given:
        owner = [i for i, pairs in enumerate(wins) if hits(pairs, name, line)]
        if owner:
            found.add(owner[0])
        elif not hits(real, name, line):
            stray += 1
    score = {"found": len(found), "of": total, "stray": stray}
    if len(given) > MAX_FINDINGS:
        passcheck.finish(False, f"more than {MAX_FINDINGS} findings", score)
    ok = len(found) == total and stray <= STRAY_ALLOWED
    passcheck.finish(ok, f"found {len(found)} of {total} defects, stray findings {stray}, {STRAY_ALLOWED} allowed", score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
