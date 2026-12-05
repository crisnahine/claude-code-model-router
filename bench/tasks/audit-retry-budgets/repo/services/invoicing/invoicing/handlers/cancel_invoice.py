"""POST /invoices/{invoice_id}/cancel: cancels an invoice that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import InvoicingHandler
from ..clients.billing import BillingClient
from ..clients.documents import DocumentsClient
from ..events import publish
from ..models import Invoice
from ..store import InvoiceStore
from ..validation import require_fields, validate_invoice


class CancelInvoiceHandler(InvoicingHandler):
    route = "POST /invoices/{invoice_id}/cancel"
    deadline_seconds = 24

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = InvoiceStore(ctx.database)
        self.billing = BillingClient(ctx)
        self.documents = DocumentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, invoice_id=request.params["invoice_id"])
        invoice = Invoice.from_dict(body)
        previous = self.store.get(invoice.invoice_id)
        if previous is not None and previous.status != invoice.status:
            self.log.info("%s moves from %s to %s", invoice.label(), previous.status, invoice.status)
        charges = self.billing.list_charges({"invoice_id": invoice.invoice_id})
        if not charges:
            raise NotFound("no list charges for %s" % invoice.invoice_id)
        for item in body.get("items", []):
            self.billing.apply_credit({"invoice_id": invoice.invoice_id, "item": item})
        if invoice.account_id:
            store_reply = self.documents.store({"invoice_id": invoice.invoice_id, "currency": invoice.currency})
            self.log.debug("store answered for %s", invoice.invoice_id)
        if not invoice.account_id:
            raise BadRequest("account_id is required")
        return self.respond(202, invoice.to_dict())
