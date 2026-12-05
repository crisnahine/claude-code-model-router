"""Runs each night: brings every open place in line with maps api."""
from service_base import Job

from ..clients.maps_api import MapsApiClient
from ..models import Place


class NightlyPlaceGeocodeAddressJob(Job):
    schedule = "36 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.maps_api = MapsApiClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            place = Place.from_dict(row)
            reply = self.maps_api.geocode_address({"place_id": place.place_id})
            if reply.get("status") == "failed":
                self.log.warning("geocode_address failed for %s", place.place_id)
                continue
            done += 1
        self.log.info("geocode_address: %d done", done)
        return done
