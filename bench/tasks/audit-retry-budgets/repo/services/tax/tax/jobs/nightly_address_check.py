"""Runs each night: brings every open filing in line with address check."""
from service_base import Job

from ..clients.address_check import AddressCheckClient
from ..models import Filing


class NightlyFilingNormalizeJob(Job):
    schedule = "31 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.address_check = AddressCheckClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            filing = Filing.from_dict(row)
            reply = self.address_check.normalize({"filing_id": filing.filing_id})
            if reply.get("status") == "failed":
                self.log.warning("normalize failed for %s", filing.filing_id)
                continue
            done += 1
        self.log.info("normalize: %d done", done)
        return done
