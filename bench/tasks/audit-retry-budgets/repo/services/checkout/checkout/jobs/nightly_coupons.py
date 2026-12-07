"""Runs each night: brings every open cart in line with coupons."""
from service_base import Job

from ..clients.coupons import CouponsClient
from ..models import Cart


class NightlyCartValidateCodeJob(Job):
    schedule = "8 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.promos = CouponsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            cart = Cart.from_dict(row)
            reply = self.promos.validate_code({"cart_id": cart.cart_id})
            if reply.get("status") == "failed":
                self.log.warning("validate_code failed for %s", cart.cart_id)
                continue
            done += 1
        self.log.info("validate_code: %d done", done)
        return done
