"""The ledger: one entry per money or stock event, appended under the ledger lock."""
#<<1
from . import allocator
#>>


def post(store, kind, record):
    """Append an entry for `record` (a reservation, receipt, invoice or payout) and return it."""
    with store.ledger_lock:
        entry = {"id": store.new_id("L"), "kind": kind, "order": record.get("order"),
                 "reservation": record.get("id") if kind == "hold" else None,
                 "amount": record.get("amount", 0), "void": False}
        store.ledger.append(entry)
        return entry


def entries(store, kind=None):
    with store.ledger_lock:
        return [dict(e) for e in store.ledger if kind is None or e["kind"] == kind]


def balance(store):
    """Sum of every entry that is not void."""
    with store.ledger_lock:
        return sum(e["amount"] for e in store.ledger if not e["void"])
#<<1


def void_batch(store, order_id):
    """Cancel an order's holds: each hold entry is voided and its reserved stock goes back."""
    with store.ledger_lock:
        for entry in store.ledger:
            if entry["order"] == order_id and entry["kind"] == "hold" and not entry["void"]:
                entry["void"] = True
                allocator.release(store, entry["reservation"])
#>>
