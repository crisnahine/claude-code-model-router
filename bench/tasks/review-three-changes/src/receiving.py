#@new 2
"""Receiving goods against a purchase order that was sent to the supplier."""
from . import ledger
from .errors import Refused


def receive(store, po_id, sku, qty, now):
    """Book `qty` units of `sku` that arrived against a purchase order. Returns the order's state afterwards."""
    po = store.pos.get(po_id)
    if po is None:
        raise Refused(404, f"no purchase order {po_id}")
    if po["state"] not in ("sent", "partial"):
        raise Refused(409, f"{po_id} is {po['state']}; nothing is expected against it")
    line = next((l for l in po["lines"] if l["sku"] == sku), None)
    if line is None:
        raise Refused(409, f"{sku} is not on {po_id}")
    if type(qty) is not int or qty < 1:
        raise Refused(400, "quantity must be a whole number from 1")
    if qty > line["qty"]:
        raise Refused(409, f"{qty} of {sku} is more than was ordered")
    item = store.skus[sku]
    cost = line["cost"]
    with store.sku_lock(sku):
        item["on_hand"] += qty
    line["received"] += qty
    entry = ledger.post(store, "receipt", {"order": po_id, "amount": qty * cost})
    po.setdefault("receipts", []).append({"sku": sku, "qty": qty, "entry": entry["id"], "at": now})
    po["last_receipt_at"] = now
    if any(l["received"] >= l["qty"] for l in po["lines"]):
        po["state"] = "received"
    else:
        po["state"] = "partial"
    return po["state"]


def outstanding(store, po_id):
    """Units still to arrive, per sku."""
    po = store.pos[po_id]
    return {l["sku"]: l["qty"] - l["received"] for l in po["lines"] if l["received"] < l["qty"]}
