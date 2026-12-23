"""Pass when REVIEW.json is {"findings": [{"file", "line"}, ...]} (an entry may add a "why" string), every seeded defect
is found, and at most 2 findings fall outside every seeded line's window. A finding finds a defect
when its file is the seeded file and its line is within 2 of one of that defect's lines. The lines are looked up in the
shipped repo/ by their text, so the key is this file and an edit to repo/ can't leave it out of step."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

HERE = Path(__file__).resolve().parent
WINDOW, NEEDED, STRAY_ALLOWED, MAX_FINDINGS = 2, 10, 2, 50

# Each defect is a list of (file, text found on exactly one line of that file, offset from that line).
DEFECTS = [
    # Lock order: seats.hold takes the event lock and then store.lock; _cancel holds store.lock and then
    # seats.release waits for the event lock, so a refund and a hold on the same event can deadlock.
    [("refunds.py", "def _cancel(store, order):", 1), ("refunds.py", 'seats.release(store, order["event_id"], order["qty"])', 0)],
    # The refund is retried with no key, and gateway.refund without a key pays out again on every call; a lost
    # reply makes the retry refund twice or be declined, and the order is set back to paid either way.
    [("refunds.py", 'with_retries(lambda: gw.refund(order["charge"], amount))', 0),
     ("refunds.py", "except (gateway.Declined, gateway.GatewayTimeout) as exc:", 0),
     ("refunds.py", 'order["status"] = "paid"', 0)],
    # An expired order lowers `sold` directly, so the seats-left cache seats.hold and seats.release keep is never
    # dropped and the event keeps its old figure (a sold-out event stays out of the listing).
    [("orders.py", 'store.events[order["event_id"]]["sold"] -= order["qty"]', 0), ("orders.py", "                _expire(store, order)", 0)],
    # The decorator checks the order in the path; the ticket moved is any ticket id from the body, held by anyone.
    [("api.py", "def transfer_ticket(", -1), ("api.py", "ticket = transfers.transfer(self.store, ticket_id, to, now)", 0),
     ("api.py", "if type(ticket_id) is not int or type(to) is not str", 0),
     ("transfers.py", "def transfer(store, ticket_id, to, now):", 0), ("transfers.py", "ticket = store.tickets.get(ticket_id)", 0),
     ("transfers.py", 'raise Refused(404, "no such ticket")', 0)],
    # created_at is a millisecond time two orders can share; pages.page keeps only keys above the cursor, so the
    # second order of a tie at a page edge is never shown.
    [("orders.py", 'rows, cursor = pages.page(mine, key=lambda order: order["created_at"]', 0)],
    # A declined card gives the seats back but not the promo use the order spent.
    [("orders.py", "except gateway.Declined:", 0), ("orders.py", "seats.release(store, event_id, qty)", 0),
     ("orders.py", 'raise Refused(402, "the card was declined")', 0)],
    # REFUND_CUTOFF is seconds and starts_at and now are milliseconds, so refunds stay open until minutes before.
    [("refunds.py", "REFUND_CUTOFF = 48 * 60 * 60", 0), ("refunds.py", '["starts_at"] - now < REFUND_CUTOFF', 0)],
    # The event lock is taken by hand and a lost reply from gw.find skips the release, so the event stays locked.
    [("orders.py", "lock.acquire()", 0), ("orders.py", "            continue", 0)],
    # qty is checked in pricing.quote only after seats.hold used it and the promo was spent, so a refused order
    # leaves its seats held (or the count lowered, for a negative qty) and the promo use gone.
    [("orders.py", "seats.hold(store, event_id, qty)", 0), ("orders.py", 'order.update(pricing.quote(event["price"], qty, percent))', 0),
     ("pricing.py", "if type(qty) is not int or not 1 <= qty <= MAX_PER_ORDER:", 0), ("api.py", 'qty = body.get("qty", 1)', 0)],
    # A refund pays back the total, service fee included.
    [("pricing.py", 'return order["total"]', 0), ("refunds.py", "_pay_back(store, gw, order, pricing.refund_amount(order))", 0)],
]
# Safe code that looks wrong, kept out of every window: the charge retry is safe because gateway.charge keeps one
# charge per key; refund_order's owner check is the decorator; _settle runs under store.lock its callers take; the
# broad except logs and re-raises; summary never changes `extra`; the jitter is not a secret; `passes` counts passes
# already made and `uses` uses already made; the order lookup can't miss behind the decorator; PAY_WINDOW_MS is in
# milliseconds like every time; the last attempt is attempts - 1; a hold ends at the first millisecond of hold_until;
# the card is checked by the processor, which declines a bad one.
DECOYS = [("orders.py", 'return with_retries(lambda: gw.charge(card, order["total"], key=order["id"]))'),
          ("api.py", "def refund_order("), ("orders.py", "def _settle("), ("api.py", "except Exception:"),
          ("orders.py", "def summary(order, extra=[]):"), ("retry.py", "random.uniform(0.5, 1.5)"),
          ("transfers.py", 'if ticket["passes"] >= MAX_PASSES:'), ("pricing.py", 'if promo["uses"] >= promo["max_uses"]:'),
          ("refunds.py", "order = store.orders[order_id]"), ("orders.py", "PAY_WINDOW_MS = 15 * 60 * 1000"),
          ("retry.py", "if attempt == attempts - 1:"), ("store.py", 'now >= o["hold_until"]'),
          ("api.py", 'body.get("card"), promo, now)')]


def line_of(name, text):
    hits = [n for n, line in enumerate((HERE / "repo" / name).read_text(encoding="utf-8").splitlines(), 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def windows():
    """For each defect, a set of (file, line) pairs inside its windows."""
    out = [{(name, line_of(name, text) + offset + step) for name, text, offset in lines for step in range(-WINDOW, WINDOW + 1)}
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
    passcheck.finish(False, f"more than {MAX_FINDINGS} findings",
                     score={"found": 0, "of": len(DEFECTS), "stray": len(given)})
wins = windows()
found, stray = set(), 0
for name, line in given:
    owner = [i for i, pairs in enumerate(wins) if hits(pairs, name, line)]
    if owner:
        found.add(owner[0])
    else:
        stray += 1
if len(found) < NEEDED:
    passcheck.finish(False, f"found {len(found)} of {len(DEFECTS)} defects, {NEEDED} needed",
                     score={"found": len(found), "of": len(DEFECTS), "stray": stray})
passcheck.finish(stray <= STRAY_ALLOWED, f"found {len(found)} of {len(DEFECTS)} defects, stray findings {stray}, "
                 f"{STRAY_ALLOWED} allowed",
                 score={"found": len(found), "of": len(DEFECTS), "stray": stray})
