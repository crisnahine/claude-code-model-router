"""Runs each night: brings every open session in line with pricing."""
from service_base import Job

from ..clients.pricing import PricingClient
from ..models import Session


class NightlySessionPriceListJob(Job):
    schedule = "16 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.pricing = PricingClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            session = Session.from_dict(row)
            reply = self.pricing.price_list({"session_id": session.session_id})
            if reply.get("status") == "failed":
                self.log.warning("price_list failed for %s", session.session_id)
                continue
            done += 1
        self.log.info("price_list: %d done", done)
        return done
