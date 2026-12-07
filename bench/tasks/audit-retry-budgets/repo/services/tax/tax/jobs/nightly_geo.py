"""Runs each night: brings every open rate in line with geo."""
from service_base import Job

from ..clients.geo import GeoClient
from ..models import Rate


class NightlyRateGeocodeJob(Job):
    schedule = "24 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.locator = GeoClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            rate = Rate.from_dict(row)
            reply = self.locator.geocode({"rate_id": rate.rate_id})
            if reply.get("status") == "failed":
                self.log.warning("geocode failed for %s", rate.rate_id)
                continue
            done += 1
        self.log.info("geocode: %d done", done)
        return done
