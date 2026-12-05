"""Runs each night: brings every open synonym in line with pricing."""
from service_base import Job

from ..clients.pricing import PricingClient
from ..models import Synonym


class NightlySynonymQuoteJob(Job):
    schedule = "12 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.pricing = PricingClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            synonym = Synonym.from_dict(row)
            reply = self.pricing.quote({"synonym_id": synonym.synonym_id})
            if reply.get("status") == "failed":
                self.log.warning("quote failed for %s", synonym.synonym_id)
                continue
            done += 1
        self.log.info("quote: %d done", done)
        return done
