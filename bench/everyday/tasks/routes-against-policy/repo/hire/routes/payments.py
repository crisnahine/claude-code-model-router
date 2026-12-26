"""Money in and money out."""
from decimal import Decimal

from hire.access import only, permission, requires
from hire.domain import ledger
from hire.domain.money import parse, text
from hire.http import BadRequest, Conflict, NotFound, Response
from hire.routing import Group

group = Group("/v1/payments", default=permission("payments.read"))


@group.get()
def list_payments(request):
    query = request.query
    found = request.store.payments.find(**({"invoice_id": query["invoice_id"]} if query.get("invoice_id") else {}))
    if query.get("kind"):
        found = [p for p in found if p["kind"] == query["kind"]]
    return Response({"payments": found})


@group.post()
@requires("payments.create")
def pay(request):
    """Starts a payment on an invoice. The provider's callback books it once the money is there."""
    invoice = request.store.invoices.get(request.field("invoice_id"))
    if invoice is None:
        raise NotFound("no such invoice")
    request.caller.must_own(invoice["customer_id"])
    owed = ledger.balance(invoice, request.store.payments.find(invoice_id=invoice["id"]))
    amount = parse(request.field("amount", (str, int)))
    if invoice["status"] == "void" or amount > owed:
        raise Conflict("that is more than what is owed", owed=text(max(owed, Decimal(0))))
    payment = request.store.payments.add(invoice_id=invoice["id"], customer_id=invoice["customer_id"], amount=text(amount),
                                         kind="started", at=request.store.now().isoformat(), reference=None)
    return Response(payment, 202)


@group.post("/{payment_id}/refund")
@requires("payments.read", "payments.refund")
def refund(request, payment_id):
    """Pays a payment back, whole or in part."""
    payment = request.store.payments.get(payment_id)
    if payment is None:
        raise NotFound("no such payment")
    left = ledger.refundable(payment, request.store.payments.find())
    amount = parse(request.field("amount", (str, int), required=False, default=text(left) if left > 0 else "0"))
    if amount > left:
        raise Conflict("that is more than what is left of this payment", left=text(left))
    back = request.store.payments.add(invoice_id=payment["invoice_id"], customer_id=payment["customer_id"],
                                      amount=text(amount), kind="refund", refund_of=payment_id,
                                      at=request.store.now().isoformat(), reference=payment["reference"])
    request.store.note(request, f"payment.refund: {request.field('reason')}", back["id"])
    return Response(back, 201)


@group.post("/payouts")
@requires("payments.payout")
def release_payout(request):
    """Sends money to a supplier's bank account."""
    amount = parse(request.field("amount", (str, int)))
    account = request.field("account").replace(" ", "").upper()
    if len(account) < 15 or not account[:2].isalpha() or not account[2:].isalnum():
        raise BadRequest("this isn't a bank account number", field="account")
    payout = request.store.payments.add(invoice_id=None, customer_id=None, amount=text(amount), kind="payout",
                                        at=request.store.now().isoformat(), reference=request.field("reference"),
                                        account=account)
    request.store.note(request, "payment.payout", payout["id"])
    return Response(payout, 201)


@group.post("/webhook")
@only("service")
def provider_callback(request):
    """The payment provider tells us how a payment ended."""
    payment = request.store.payments.get(request.field("payment_id"))
    if payment is None or payment["kind"] not in ("started", "failed"):
        raise Conflict("this payment isn't waiting for an answer")
    payment.update(kind="payment" if request.field("result") == "paid" else "failed", reference=request.field("reference"))
    return Response({"id": payment["id"], "kind": payment["kind"]})
