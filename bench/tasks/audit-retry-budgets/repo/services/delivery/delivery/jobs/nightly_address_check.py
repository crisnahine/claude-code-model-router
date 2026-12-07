"""Runs each night: brings every open route in line with address check."""
from service_base import Job

from ..clients.address_check import AddressCheckClient
from ..models import Route


class NightlyRouteNormalizeJob(Job):
    schedule = "3 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.addresses = AddressCheckClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            route = Route.from_dict(row)
            reply = self.addresses.normalize({"route_id": route.route_id})
            if reply.get("status") == "failed":
                self.log.warning("normalize failed for %s", route.route_id)
                continue
            done += 1
        self.log.info("normalize: %d done", done)
        return done
