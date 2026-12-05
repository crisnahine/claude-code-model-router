"""POST /invoices/export: exports invoices for a date range."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import InvoicingHandler
from ..clients.billing import BillingClient
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Invoice
from ..store import InvoiceStore
from ..validation import require_fields, validate_invoice


class ExportInvoicesHandler(InvoicingHandler):
    route = "POST /invoices/export"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = InvoiceStore(ctx.database)
        self.billing = BillingClient(ctx)
        self.tax = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("invoice_id", "")
        invoice = Invoice.from_dict(body)
        self.store.save(invoice)
        vat = self.tax.validate_vat({"invoice_id": invoice.invoice_id})
        self.log.info("validate_vat for %s: %s", invoice.invoice_id, vat.get("status"))
        charges = retry_call(self.billing.list_charges, {"invoice_id": invoice.invoice_id, "currency": invoice.currency})
        invoice.status = charges.get("status", invoice.status)
        invoice.updated_at = self.now()
        return self.respond(202, invoice.to_dict())
