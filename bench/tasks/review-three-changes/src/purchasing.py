#@new 2
"""Purchase orders: a clerk drafts one, an approver approves it, and approval sends it to the supplier."""
from .errors import Refused, SupplierDown
from .retry import with_retries

ROLES = ("clerk", "buyer", "approver")


def create(store, user, lines, now):
    """Draft a purchase order from (sku, qty, unit_cost) lines and return a copy of it."""
    if user["role"] not in ROLES:
        raise Refused(403, "you can't draft purchase orders")
    if not lines:
        raise Refused(400, "a purchase order needs at least one line")
    drafted = []
    for sku, qty, cost in lines:
        if sku not in store.skus:
            raise Refused(404, f"no sku {sku}")
        if type(qty) is not int or qty < 1 or type(cost) is not int or cost < 0:
            raise Refused(400, "quantity is a whole number from 1 and cost is whole cents")
        drafted.append({"sku": sku, "qty": qty, "cost": cost, "received": 0})
    po = {"id": store.new_id("P"), "created_by": user["name"], "state": "draft", "lines": drafted,
          "supplier_ref": None, "at": now}
    store.pos[po["id"]] = po
    return dict(po)


def approve(store, user, po_id, supplier, now):
    """Approve a draft and send it to the supplier. Returns the purchase order's state and the supplier's reference."""
    po = store.pos.get(po_id)
    if po is None:
        raise Refused(404, f"no purchase order {po_id}")
    if user["role"] != "approver":
        raise Refused(403, "only an approver can approve a purchase order")
    if po["state"] != "draft":
        raise Refused(409, f"{po_id} is {po['state']}, not a draft")
    po["state"] = "approved"
    lines = [(l["sku"], l["qty"], l["cost"]) for l in po["lines"]]
    try:
        order = with_retries(lambda: supplier.submit(lines, key=po["id"]))
    except SupplierDown:
        return po["state"], None
    po["supplier_ref"], po["state"] = order["ref"], "sent"
    return po["state"], order["ref"]


def resend(store, po_id, supplier):
    """Send an approved order the supplier never got; the key is the order's id, so a repeat can't place it twice."""
    po = store.pos[po_id]
    if po["state"] != "approved":
        return po["state"], po["supplier_ref"]
    order = with_retries(lambda: supplier.submit([(l["sku"], l["qty"], l["cost"]) for l in po["lines"]], key=po["id"]))
    po["supplier_ref"], po["state"] = order["ref"], "sent"
    return po["state"], order["ref"]
