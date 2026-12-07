"""Runs each night: brings every open stock in line with catalog."""
from service_base import Job

from ..clients.catalog import CatalogClient
from ..models import Stock


class NightlyStockSearchProductsJob(Job):
    schedule = "56 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.products = CatalogClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            stock = Stock.from_dict(row)
            reply = self.products.search_products({"stock_id": stock.stock_id})
            if reply.get("status") == "failed":
                self.log.warning("search_products failed for %s", stock.stock_id)
                continue
            done += 1
        self.log.info("search_products: %d done", done)
        return done
