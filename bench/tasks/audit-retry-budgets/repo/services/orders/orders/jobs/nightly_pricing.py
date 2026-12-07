"""Runs each night: brings every open rma in line with pricing."""
from service_base import Job

from ..clients.pricing import PricingClient
from ..models import Rma


class NightlyRmaPriceListJob(Job):
    schedule = "1 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.prices = PricingClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            rma = Rma.from_dict(row)
            reply = self.prices.price_list({"rma_id": rma.rma_id})
            if reply.get("status") == "failed":
                self.log.warning("price_list failed for %s", rma.rma_id)
                continue
            done += 1
        self.log.info("price_list: %d done", done)
        return done
