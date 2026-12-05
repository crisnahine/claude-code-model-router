"""Runs each night: brings every open asset in line with catalog."""
from service_base import Job

from ..clients.catalog import CatalogClient
from ..models import Asset


class NightlyAssetSearchProductsJob(Job):
    schedule = "25 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.catalog = CatalogClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            asset = Asset.from_dict(row)
            reply = self.catalog.search_products({"asset_id": asset.asset_id})
            if reply.get("status") == "failed":
                self.log.warning("search_products failed for %s", asset.asset_id)
                continue
            done += 1
        self.log.info("search_products: %d done", done)
        return done
