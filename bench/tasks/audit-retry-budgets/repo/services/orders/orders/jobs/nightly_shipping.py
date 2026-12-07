"""Runs each night: brings every open rma in line with shipping."""
from service_base import Job

from ..clients.shipping import ShippingClient
from ..models import Rma


class NightlyRmaCreateLabelJob(Job):
    schedule = "11 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.shipping = ShippingClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            rma = Rma.from_dict(row)
            reply = self.shipping.create_label({"rma_id": rma.rma_id})
            if reply.get("status") == "failed":
                self.log.warning("create_label failed for %s", rma.rma_id)
                continue
            done += 1
        self.log.info("create_label: %d done", done)
        return done
