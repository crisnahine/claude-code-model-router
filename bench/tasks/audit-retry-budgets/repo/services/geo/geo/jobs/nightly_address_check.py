"""Runs each night: brings every open place in line with address check."""
from service_base import Job

from ..clients.address_check import AddressCheckClient
from ..models import Place


class NightlyPlaceNormalizeJob(Job):
    schedule = "6 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.addresses = AddressCheckClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            place = Place.from_dict(row)
            reply = self.addresses.normalize({"place_id": place.place_id})
            if reply.get("status") == "failed":
                self.log.warning("normalize failed for %s", place.place_id)
                continue
            done += 1
        self.log.info("normalize: %d done", done)
        return done
