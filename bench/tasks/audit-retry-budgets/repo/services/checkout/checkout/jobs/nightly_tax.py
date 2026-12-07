"""Runs each night: brings every open cart in line with tax."""
from service_base import Job

from ..clients.tax import TaxClient
from ..models import Cart


class NightlyCartValidateVatJob(Job):
    schedule = "59 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.tax = TaxClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            cart = Cart.from_dict(row)
            reply = self.tax.validate_vat({"cart_id": cart.cart_id})
            if reply.get("status") == "failed":
                self.log.warning("validate_vat failed for %s", cart.cart_id)
                continue
            done += 1
        self.log.info("validate_vat: %d done", done)
        return done
