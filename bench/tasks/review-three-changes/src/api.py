"""Request handlers. Each takes the caller (a user record), the JSON body and the time, and returns (status, body)."""
from . import allocator, ledger, stock_cache
#<<1
from . import sweeper
#>>
#<<2
from . import purchasing, receiving
#>>
#<<3
from . import credit_notes, invoicing, late_fees
#>>
from .errors import Refused

LOW = "low"


class Api:
    def __init__(self, store, processor=None, supplier=None):
        self.store = store
        self.processor = processor
        self.supplier = supplier

    def handle(self, name, user, body, now):
        if user is None:
            return 401, {"error": "login required"}
        handler = getattr(self, name, None)
        if handler is None or name.startswith("_"):
            return 404, {"error": "no such handler"}
        try:
            return 200, handler(user, body, now)
        except Refused as exc:
            return exc.status, {"error": exc.message}

    def list_stock(self, user, body, now):
        rows = []
        for sku in sorted(self.store.skus):
            free = stock_cache.available(self.store, sku)
            rows.append({"sku": sku, "available": free, "label": LOW if free <= 5 else "ok"})
        return {"stock": rows}

    def view_sku(self, user, body, now):
        item = self.store.skus.get(body.get("sku"))
        if item is None:
            raise Refused(404, "no such sku")
        return {"sku": item["sku"], "on_hand": item["on_hand"], "available": stock_cache.available(self.store, item["sku"])}

    def ledger_total(self, user, body, now):
        return {"balance": ledger.balance(self.store)}
#<<1

    def reserve_order(self, user, body, now):
        order_id = self.store.new_id("O")
        lines = [(l["sku"], l["qty"]) for l in body.get("lines", [])]
        made = allocator.reserve(self.store, order_id, lines, now)
        return {"order": order_id, "reservations": [r["id"] for r in made]}

    def cancel_order(self, user, body, now):
        ledger.void_batch(self.store, body["order"])
        return {"cancelled": body["order"]}

    def sweep(self, user, body, now):
        if user["role"] != "admin":
            raise Refused(403, "admin only")
        return {"expired": sweeper.sweep(self.store, now), "lapsed": sweeper.sweep_backorders(self.store, now)}
#>>
#<<2

    def draft_po(self, user, body, now):
        lines = [(l["sku"], l["qty"], l["cost"]) for l in body.get("lines", [])]
        return purchasing.create(self.store, user, lines, now)

    def approve_po(self, user, body, now):
        state, ref = purchasing.approve(self.store, user, body["po"], self.supplier, now)
        return {"state": state, "supplier_ref": ref}

    def receive_goods(self, user, body, now):
        state = receiving.receive(self.store, body["po"], body["sku"], body["qty"], now)
        return {"state": state, "outstanding": receiving.outstanding(self.store, body["po"])}
#>>
#<<3

    def issue_invoice(self, user, body, now):
        inv = invoicing.issue(self.store, body["customer"], now)
        return {"invoice": inv}

    def pay_invoice(self, user, body, now):
        return invoicing.pay(self.store, self.processor, body["invoice"], body["card"], now)

    def credit_note(self, user, body, now):
        returned = [(r["sku"], r["qty"]) for r in body["returned"]]
        return credit_notes.issue(self.store, self.processor, body["invoice"], returned, now)

    def run_late_fees(self, user, body, now):
        if user["role"] != "admin":
            raise Refused(403, "admin only")
        return {"charged": late_fees.apply(self.store, now)}
#>>
