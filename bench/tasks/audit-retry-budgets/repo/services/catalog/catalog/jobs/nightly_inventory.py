"""Runs each night: brings every open product in line with inventory."""
from service_base import Job

from ..clients.inventory import InventoryClient
from ..models import Product


class NightlyProductStockLevelJob(Job):
    schedule = "49 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.inventory = InventoryClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            product = Product.from_dict(row)
            reply = self.inventory.stock_level({"product_id": product.product_id})
            if reply.get("status") == "failed":
                self.log.warning("stock_level failed for %s", product.product_id)
                continue
            done += 1
        self.log.info("stock_level: %d done", done)
        return done
