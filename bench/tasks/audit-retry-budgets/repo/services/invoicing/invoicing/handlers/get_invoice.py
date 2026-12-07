"""GET /invoices/{invoice_id}: returns one invoice."""
from service_base import BadRequest, Conflict, NotFound

from .base import InvoicingHandler
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Invoice
from ..store import InvoiceStore
from ..validation import require_fields, validate_invoice


class GetInvoiceHandler(InvoicingHandler):
    route = "GET /invoices/{invoice_id}"
    deadline_seconds = 4.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = InvoiceStore(ctx.database)
        self.tax_engine = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, invoice_id=request.params["invoice_id"])
        invoice = Invoice.from_dict(body)
        rates_for_reply = self.tax_engine.rates_for({"invoice_id": invoice.invoice_id})
        if invoice.status == "closed":
            raise Conflict("invoice %s is closed" % invoice.invoice_id)
        invoice.updated_at = self.now()
        invoice.total_cents = max(0, invoice.total_cents)
        if not invoice.total_cents:
            raise BadRequest("total_cents is required")
        self._refresh_invoice(invoice, body)
        self._record(invoice, body)
        return self.respond(200, invoice.to_dict())

    def _refresh_invoice(self, invoice, body):
        self.store.save(invoice)
        publish(self.ctx, "invoice.get", invoice.to_dict())
        return invoice

    def _record(self, invoice, body):
        previous = self.store.get(invoice.invoice_id)
        if previous is not None and previous.status != invoice.status:
            self.log.info("%s moves from %s to %s", invoice.label(), previous.status, invoice.status)
        if invoice.is_final():
            self.log.info("%s is final, leaving it as it is", invoice.label())
        self.log.debug("get invoice %s, total_cents=%s", invoice.invoice_id, invoice.total_cents)
