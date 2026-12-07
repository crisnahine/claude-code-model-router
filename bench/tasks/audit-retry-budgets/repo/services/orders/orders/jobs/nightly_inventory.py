"""Runs each night: brings every open rma in line with inventory."""
from service_base import Job

from ..clients.inventory import InventoryClient
from ..models import Rma


class NightlyRmaReleaseJob(Job):
    schedule = "12 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.inventory = InventoryClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            rma = Rma.from_dict(row)
            reply = self.inventory.release({"rma_id": rma.rma_id})
            if reply.get("status") == "failed":
                self.log.warning("release failed for %s", rma.rma_id)
                continue
            done += 1
        self.log.info("release: %d done", done)
        return done
