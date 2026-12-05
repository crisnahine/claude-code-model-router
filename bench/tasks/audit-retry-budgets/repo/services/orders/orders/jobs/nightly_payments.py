"""Runs each night: brings every open order in line with payments."""
from service_base import Job

from ..clients.payments import PaymentsClient
from ..models import Order


class NightlyOrderVoidJob(Job):
    schedule = "9 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.payments = PaymentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            order = Order.from_dict(row)
            reply = self.payments.void({"order_id": order.order_id})
            if reply.get("status") == "failed":
                self.log.warning("void failed for %s", order.order_id)
                continue
            done += 1
        self.log.info("void: %d done", done)
        return done
