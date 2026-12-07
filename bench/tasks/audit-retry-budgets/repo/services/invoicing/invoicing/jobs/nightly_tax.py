"""Runs each night: brings every open invoice in line with tax."""
from service_base import Job

from ..clients.tax import TaxClient
from ..models import Invoice


class NightlyInvoiceRatesForJob(Job):
    schedule = "15 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.tax_engine = TaxClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            invoice = Invoice.from_dict(row)
            reply = self.tax_engine.rates_for({"invoice_id": invoice.invoice_id})
            if reply.get("status") == "failed":
                self.log.warning("rates_for failed for %s", invoice.invoice_id)
                continue
            done += 1
        self.log.info("rates_for: %d done", done)
        return done
