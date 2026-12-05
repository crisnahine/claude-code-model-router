"""Runs each night: brings every open place in line with object store."""
from service_base import Job

from ..clients.object_store import ObjectStoreClient
from ..models import Place


class NightlyPlacePutObjectJob(Job):
    schedule = "20 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.object_store = ObjectStoreClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            place = Place.from_dict(row)
            reply = self.object_store.put_object({"place_id": place.place_id})
            if reply.get("status") == "failed":
                self.log.warning("put_object failed for %s", place.place_id)
                continue
            done += 1
        self.log.info("put_object: %d done", done)
        return done
