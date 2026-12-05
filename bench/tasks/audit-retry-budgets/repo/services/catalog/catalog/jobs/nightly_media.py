"""Runs each night: brings every open variant in line with media."""
from service_base import Job

from ..clients.media import MediaClient
from ..models import Variant


class NightlyVariantDeleteAssetJob(Job):
    schedule = "13 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.assets = MediaClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            variant = Variant.from_dict(row)
            reply = self.assets.delete_asset({"variant_id": variant.variant_id})
            if reply.get("status") == "failed":
                self.log.warning("delete_asset failed for %s", variant.variant_id)
                continue
            done += 1
        self.log.info("delete_asset: %d done", done)
        return done
