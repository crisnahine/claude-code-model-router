"""Runs each night: brings every open synonym in line with catalog."""
from service_base import Job

from ..clients.catalog import CatalogClient
from ..models import Synonym


class NightlySynonymListVariantsJob(Job):
    schedule = "56 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.catalog = CatalogClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            synonym = Synonym.from_dict(row)
            reply = self.catalog.list_variants({"synonym_id": synonym.synonym_id})
            if reply.get("status") == "failed":
                self.log.warning("list_variants failed for %s", synonym.synonym_id)
                continue
            done += 1
        self.log.info("list_variants: %d done", done)
        return done
