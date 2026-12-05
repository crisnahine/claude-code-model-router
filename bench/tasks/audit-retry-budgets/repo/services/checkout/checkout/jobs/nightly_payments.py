"""Runs each night: brings every open cart in line with payments."""
from service_base import Job

from ..clients.payments import PaymentsClient
from ..models import Cart


class NightlyCartVoidJob(Job):
    schedule = "23 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.psp = PaymentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            cart = Cart.from_dict(row)
            reply = self.psp.void({"cart_id": cart.cart_id})
            if reply.get("status") == "failed":
                self.log.warning("void failed for %s", cart.cart_id)
                continue
            done += 1
        self.log.info("void: %d done", done)
        return done
