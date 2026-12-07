"""Runs each night: brings every open variant in line with pricing."""
from service_base import Job

from ..clients.pricing import PricingClient
from ..models import Variant


class NightlyVariantPriceListJob(Job):
    schedule = "49 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.prices = PricingClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            variant = Variant.from_dict(row)
            reply = self.prices.price_list({"variant_id": variant.variant_id})
            if reply.get("status") == "failed":
                self.log.warning("price_list failed for %s", variant.variant_id)
                continue
            done += 1
        self.log.info("price_list: %d done", done)
        return done
