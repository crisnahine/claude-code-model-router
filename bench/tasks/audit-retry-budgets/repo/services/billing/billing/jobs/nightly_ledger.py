"""Runs each night: brings every open credit in line with ledger."""
from service_base import Job

from ..clients.ledger import LedgerClient
from ..models import Credit


class NightlyCreditPostEntryJob(Job):
    schedule = "1 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.books = LedgerClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            credit = Credit.from_dict(row)
            reply = self.books.post_entry({"credit_id": credit.credit_id})
            if reply.get("status") == "failed":
                self.log.warning("post_entry failed for %s", credit.credit_id)
                continue
            done += 1
        self.log.info("post_entry: %d done", done)
        return done
