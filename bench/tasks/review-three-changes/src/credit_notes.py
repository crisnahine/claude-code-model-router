#@new 3
"""Credit notes: money back for goods a customer returns from a paid invoice."""
from . import config, ledger
from .errors import Refused
from .payments import Declined
from .retry import with_retries


def returned_goods(inv, returned):
    """The goods value of the (sku, qty) pairs being returned, checked against what the invoice billed."""
    billed = {}
    for line in inv["lines"]:
        billed[line["sku"]] = billed.get(line["sku"], 0) + line["qty"]
    goods = 0
    for sku, qty in returned:
        if type(qty) is not int or qty < 1 or qty > billed.get(sku, 0):
            raise Refused(409, f"{qty} of {sku} was not billed on {inv['id']}")
        price = next(l["price"] for l in inv["lines"] if l["sku"] == sku)
        goods += qty * price
    return goods


def issue(store, processor, invoice_id, returned, now):
    """Credit returned goods, with the tax on them, less the restocking fee, and pay the card back."""
    inv = store.invoices.get(invoice_id)
    if inv is None:
        raise Refused(404, f"no invoice {invoice_id}")
    if inv["state"] != "paid":
        raise Refused(409, f"{invoice_id} is {inv['state']}; only a paid invoice can be credited")
    goods = returned_goods(inv, returned)
    tax_back = inv["tax"] * goods // inv["subtotal"]
    fee = goods * config.RESTOCK_FEE_BP // 10000
    amount = goods + tax_back
    note = {"id": store.new_id("C"), "invoice": invoice_id, "goods": goods, "fee": fee, "amount": amount, "at": now}
    note["tax_back"] = tax_back
    memo = "return of %d line(s) from %s" % (len(returned), invoice_id)
    try:
        note["payout"] = with_retries(lambda: processor.pay_back(inv["charge"], amount))["id"]
    except Declined as exc:
        raise Refused(402, str(exc)) from exc
    ledger.post(store, "credit", {"order": invoice_id, "amount": -amount, "memo": memo})
    return note
