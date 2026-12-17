#@new 3
"""Invoices: everything shipped to a customer and not yet billed goes on one invoice."""
from . import config, ledger
from .errors import Refused
from .payments import Declined
from .retry import with_retries


def unbilled(store, customer):
    return [line for line in store.shipped if line["customer"] == customer and not line["billed"]]


def tax_for(store, customer, subtotal):
    """Sales tax on the subtotal, rounded to the nearest cent once for the whole invoice."""
    if store.customers[customer]["tax_exempt"]:
        return 0
    return (subtotal * config.TAX_RATE_BP + 5000) // 10000


def issue(store, customer, now):
    """Invoice a customer's unbilled goods; None when there are none."""
    if customer not in store.customers:
        raise Refused(404, f"no customer {customer}")
    lock = store.invoice_lock(customer)
    lock.acquire()
    lines = unbilled(store, customer)
    if not lines:
        return None
    try:
        subtotal = sum(l["qty"] * l["price"] for l in lines)
        tax = tax_for(store, customer, subtotal)
        terms = store.customers[customer]["terms_days"]
        inv = {"id": store.new_id("I"), "customer": customer, "lines": [dict(l) for l in lines],
               "subtotal": subtotal, "tax": tax, "total": subtotal + tax, "state": "open", "charge": None,
               "due_at": now + terms * 24 * 60 * 60 * 1000, "late_fee": False}
        for line in lines:
            line["billed"] = True
        store.invoices[inv["id"]] = inv
        ledger.post(store, "invoice", {"order": inv["id"], "amount": inv["total"]})
        return inv
    finally:
        lock.release()


def pay(store, processor, invoice_id, card, now):
    """Charge the customer's card for an open invoice; the invoice's id is the key, so a retry can't charge twice."""
    inv = store.invoices.get(invoice_id)
    if inv is None:
        raise Refused(404, f"no invoice {invoice_id}")
    if inv["state"] != "open":
        raise Refused(409, f"{invoice_id} is {inv['state']}")
    try:
        charge = with_retries(lambda: processor.charge(card, inv["total"], key=inv["id"]))
    except Declined as exc:
        raise Refused(402, str(exc)) from exc
    inv["state"], inv["charge"] = "paid", charge["id"]
    return inv
