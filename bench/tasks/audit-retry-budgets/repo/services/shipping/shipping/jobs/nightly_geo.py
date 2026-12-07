"""Runs each night: brings every open shipment in line with geo."""
from service_base import Job

from ..clients.geo import GeoClient
from ..models import Shipment


class NightlyShipmentDistanceJob(Job):
    schedule = "17 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.geo = GeoClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            shipment = Shipment.from_dict(row)
            reply = self.geo.distance({"shipment_id": shipment.shipment_id})
            if reply.get("status") == "failed":
                self.log.warning("distance failed for %s", shipment.shipment_id)
                continue
            done += 1
        self.log.info("distance: %d done", done)
        return done
