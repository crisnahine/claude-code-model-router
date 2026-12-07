"""Runs each night: brings every open slot in line with geo."""
from service_base import Job

from ..clients.geo import GeoClient
from ..models import Slot


class NightlySlotGeocodeJob(Job):
    schedule = "3 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.geo = GeoClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            slot = Slot.from_dict(row)
            reply = self.geo.geocode({"slot_id": slot.slot_id})
            if reply.get("status") == "failed":
                self.log.warning("geocode failed for %s", slot.slot_id)
                continue
            done += 1
        self.log.info("geocode: %d done", done)
        return done
