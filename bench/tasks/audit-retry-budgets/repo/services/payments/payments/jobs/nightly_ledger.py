"""Runs each night: brings every open payment in line with ledger."""
from service_base import Job

from ..clients.ledger import LedgerClient
from ..models import Payment


class NightlyPaymentReverseEntryJob(Job):
    schedule = "16 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.books = LedgerClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            payment = Payment.from_dict(row)
            reply = self.books.reverse_entry({"payment_id": payment.payment_id})
            if reply.get("status") == "failed":
                self.log.warning("reverse_entry failed for %s", payment.payment_id)
                continue
            done += 1
        self.log.info("reverse_entry: %d done", done)
        return done
