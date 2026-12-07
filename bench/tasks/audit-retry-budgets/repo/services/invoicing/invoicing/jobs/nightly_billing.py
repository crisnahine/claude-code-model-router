"""Runs each night: brings every open invoice in line with billing."""
from service_base import Job

from ..clients.billing import BillingClient
from ..models import Invoice


class NightlyInvoiceCreateChargeJob(Job):
    schedule = "39 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.billing_api = BillingClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            invoice = Invoice.from_dict(row)
            reply = self.billing_api.create_charge({"invoice_id": invoice.invoice_id})
            if reply.get("status") == "failed":
                self.log.warning("create_charge failed for %s", invoice.invoice_id)
                continue
            done += 1
        self.log.info("create_charge: %d done", done)
        return done
