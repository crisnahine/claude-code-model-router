"""Runs each night: brings every open asset in line with object store."""
from service_base import Job

from ..clients.object_store import ObjectStoreClient
from ..models import Asset


class NightlyAssetDeleteObjectJob(Job):
    schedule = "17 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.storage = ObjectStoreClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            asset = Asset.from_dict(row)
            reply = self.storage.delete_object({"asset_id": asset.asset_id})
            if reply.get("status") == "failed":
                self.log.warning("delete_object failed for %s", asset.asset_id)
                continue
            done += 1
        self.log.info("delete_object: %d done", done)
        return done
