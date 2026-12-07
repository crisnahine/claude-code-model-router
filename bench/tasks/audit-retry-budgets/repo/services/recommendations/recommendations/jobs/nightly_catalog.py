"""Runs each night: brings every open feed in line with catalog."""
from service_base import Job

from ..clients.catalog import CatalogClient
from ..models import Feed


class NightlyFeedSearchProductsJob(Job):
    schedule = "56 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.catalog = CatalogClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            feed = Feed.from_dict(row)
            reply = self.catalog.search_products({"feed_id": feed.feed_id})
            if reply.get("status") == "failed":
                self.log.warning("search_products failed for %s", feed.feed_id)
                continue
            done += 1
        self.log.info("search_products: %d done", done)
        return done
