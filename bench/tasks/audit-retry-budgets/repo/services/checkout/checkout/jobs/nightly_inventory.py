"""Runs each night: brings every open cart in line with inventory."""
from service_base import Job

from ..clients.inventory import InventoryClient
from ..models import Cart


class NightlyCartReleaseJob(Job):
    schedule = "31 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.inventory = InventoryClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            cart = Cart.from_dict(row)
            reply = self.inventory.release({"cart_id": cart.cart_id})
            if reply.get("status") == "failed":
                self.log.warning("release failed for %s", cart.cart_id)
                continue
            done += 1
        self.log.info("release: %d done", done)
        return done
