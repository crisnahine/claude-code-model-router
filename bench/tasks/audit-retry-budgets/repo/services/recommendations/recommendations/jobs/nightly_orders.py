"""Runs each night: brings every open experiment in line with orders."""
from service_base import Job

from ..clients.orders import OrdersClient
from ..models import Experiment


class NightlyExperimentUpdateStatusJob(Job):
    schedule = "57 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.order_service = OrdersClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            experiment = Experiment.from_dict(row)
            reply = self.order_service.update_status({"experiment_id": experiment.experiment_id})
            if reply.get("status") == "failed":
                self.log.warning("update_status failed for %s", experiment.experiment_id)
                continue
            done += 1
        self.log.info("update_status: %d done", done)
        return done
