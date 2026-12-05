"""Runs each night: brings every open price in line with coupons."""
from service_base import Job

from ..clients.coupons import CouponsClient
from ..models import Price


class NightlyPriceValidateCodeJob(Job):
    schedule = "32 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.coupons = CouponsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            price = Price.from_dict(row)
            reply = self.coupons.validate_code({"price_id": price.price_id})
            if reply.get("status") == "failed":
                self.log.warning("validate_code failed for %s", price.price_id)
                continue
            done += 1
        self.log.info("validate_code: %d done", done)
        return done
