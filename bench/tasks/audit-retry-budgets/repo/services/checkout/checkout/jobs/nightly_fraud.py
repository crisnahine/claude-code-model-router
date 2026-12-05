"""Runs each night: brings every open cart in line with fraud."""
from service_base import Job

from ..clients.fraud import FraudClient
from ..models import Cart


class NightlyCartScoreOrderJob(Job):
    schedule = "14 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.risk = FraudClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            cart = Cart.from_dict(row)
            reply = self.risk.score_order({"cart_id": cart.cart_id})
            if reply.get("status") == "failed":
                self.log.warning("score_order failed for %s", cart.cart_id)
                continue
            done += 1
        self.log.info("score_order: %d done", done)
        return done
