"""Runs each night: brings every open report in line with orders."""
from service_base import Job

from ..clients.orders import OrdersClient
from ..models import Report


class NightlyReportGetOrderJob(Job):
    schedule = "4 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.order_service = OrdersClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            report = Report.from_dict(row)
            reply = self.order_service.get_order({"report_id": report.report_id})
            if reply.get("status") == "failed":
                self.log.warning("get_order failed for %s", report.report_id)
                continue
            done += 1
        self.log.info("get_order: %d done", done)
        return done
