"""Runs each night: brings every open variant in line with search."""
from service_base import Job

from ..clients.search import SearchClient
from ..models import Variant


class NightlyVariantIndexDocumentJob(Job):
    schedule = "21 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.search = SearchClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            variant = Variant.from_dict(row)
            reply = self.search.index_document({"variant_id": variant.variant_id})
            if reply.get("status") == "failed":
                self.log.warning("index_document failed for %s", variant.variant_id)
                continue
            done += 1
        self.log.info("index_document: %d done", done)
        return done
