"""Runs each night: brings every open assessment in line with orders."""
from service_base import Job

from ..clients.orders import OrdersClient
from ..models import Assessment


class NightlyAssessmentGetOrderJob(Job):
    schedule = "34 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.orders = OrdersClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            assessment = Assessment.from_dict(row)
            reply = self.orders.get_order({"assessment_id": assessment.assessment_id})
            if reply.get("status") == "failed":
                self.log.warning("get_order failed for %s", assessment.assessment_id)
                continue
            done += 1
        self.log.info("get_order: %d done", done)
        return done
