"""Invoices for hires."""
from decimal import Decimal

from hire.access import permission, requires
from hire.domain import ledger
from hire.domain.money import text, to_cents
from hire.http import Conflict, NotFound, Response
from hire.routing import Group

group = Group("/v1/invoices", default=permission("invoices.read"))


def load(request, invoice_id):
    invoice = request.store.invoices.get(invoice_id)
    if invoice is None:
        raise NotFound("no such invoice")
    return invoice


@group.get()
def list_invoices(request):
    """Filters: customer_id, month (2025-10), owed (yes)."""
    caller, query = request.caller, request.query
    customer_id = caller.customer_id if caller.role == "customer" else query.get("customer_id")
    found = request.store.invoices.find(**({"customer_id": customer_id} if customer_id else {}))
    if query.get("month"):
        found = [i for i in found if i["issued"].startswith(query["month"])]
    payments = request.store.payments.find()
    shown = [ledger.summary(i, payments) for i in found]
    if query.get("owed") == "yes":
        shown = [i for i in shown if Decimal(i["owed"]) > 0 and i["status"] != "void"]
    return Response({"invoices": shown})


@group.post()
@requires("invoices.write")
def issue_invoice(request):
    booking = request.store.bookings.get(request.field("booking_id"))
    if booking is None:
        raise NotFound("no such booking")
    if any(i["status"] != "void" for i in request.store.invoices.find(booking_id=booking["id"])):
        raise Conflict("this booking has an invoice")
    total = Decimal(booking["total"])
    net = to_cents(total / (1 + request.settings.vat_rate))
    invoice = request.store.invoices.add(customer_id=booking["customer_id"], booking_id=booking["id"], net=text(net),
                                         vat=text(total - net), total=text(total), status="open",
                                         issued=request.store.today().isoformat(), sent_to=[])
    request.store.note(request, "invoice.issue", invoice["id"])
    return Response(invoice, 201)


@group.get("/{invoice_id}")
def show_invoice(request, invoice_id):
    invoice = load(request, invoice_id)
    request.caller.must_own(invoice["customer_id"])
    return Response(ledger.summary(invoice, request.store.payments.find(invoice_id=invoice_id)))


@group.get("/{invoice_id}/pdf")
def invoice_pdf(request, invoice_id):
    invoice = load(request, invoice_id)
    customer = request.store.customers.get(invoice["customer_id"])
    return Response(ledger.as_pdf(invoice, customer), content_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{invoice_id}.pdf"'})


@group.post("/{invoice_id}/send")
@requires("invoices.send")
def send_invoice(request, invoice_id):
    """To the customer's address, or to another one that the caller gives."""
    invoice = load(request, invoice_id)
    if invoice["status"] == "void":
        raise Conflict("the invoice is void")
    customer = request.store.customers.get(invoice["customer_id"])
    address = request.field("to", required=False, default=customer["email"])
    if not address:
        raise Conflict("the customer has no email address")
    invoice["sent_to"].append(address)
    invoice["status"] = "sent"
    request.store.note(request, "invoice.send", invoice_id)
    return Response({"id": invoice_id, "sent_to": address})


@group.post("/{invoice_id}/void")
@requires("invoices.send")
def void_invoice(request, invoice_id):
    """Only while nothing is paid on it. A paid one needs refunds first."""
    invoice = load(request, invoice_id)
    if invoice["status"] == "void":
        raise Conflict("the invoice is void")
    if ledger.balance(invoice, request.store.payments.find(invoice_id=invoice_id)) != Decimal(invoice["total"]):
        raise Conflict("there are payments on this invoice")
    invoice["status"] = "void"
    request.store.note(request, f"invoice.void: {request.field('reason')}", invoice_id)
    return Response(invoice)
