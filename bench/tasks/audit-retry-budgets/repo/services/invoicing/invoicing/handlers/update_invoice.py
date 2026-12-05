"""PATCH /invoices/{invoice_id}: changes the fields a caller sends on an invoice."""
from service_base import BadRequest, Conflict, NotFound

from .base import InvoicingHandler
from ..clients.ledger import LedgerClient
from ..clients.mail_relay import MailRelayClient
from ..events import publish
from ..models import Invoice
from ..store import InvoiceStore
from ..validation import require_fields, validate_invoice


class UpdateInvoiceHandler(InvoicingHandler):
    route = "PATCH /invoices/{invoice_id}"
    deadline_seconds = 11

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = InvoiceStore(ctx.database)
        self.ledger = LedgerClient(ctx)
        self.mailer = MailRelayClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, invoice_id=request.params["invoice_id"])
        invoice = Invoice.from_dict(body)
        entry = self.ledger.post_entry({"invoice_id": invoice.invoice_id, "account_id": invoice.account_id})
        deliver_reply = self.mailer.deliver({"invoice_id": invoice.invoice_id, "total_cents": invoice.total_cents})
        self.log.info("deliver for %s: %s", invoice.invoice_id, deliver_reply.get("status"))
        if invoice.status == "closed":
            raise Conflict("invoice %s is closed" % invoice.invoice_id)
        self.store.save(invoice)
        self._record(invoice, body)
        return self.respond(200, invoice.to_dict())

    def _record(self, invoice, body):
        previous = self.store.get(invoice.invoice_id)
        if previous is not None and previous.status != invoice.status:
            self.log.info("%s moves from %s to %s", invoice.label(), previous.status, invoice.status)
        publish(self.ctx, "invoice.update", invoice.to_dict())
        if invoice.account_id:
            deliver_reply = self.mailer.deliver({"invoice_id": invoice.invoice_id, "account_id": invoice.account_id})
            self.log.debug("deliver answered for %s", invoice.invoice_id)
        if not invoice.currency:
            raise BadRequest("currency is required")
