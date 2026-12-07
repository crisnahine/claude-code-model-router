"""Runs each night: brings every open report in line with catalog."""
from service_base import Job

from ..clients.catalog import CatalogClient
from ..models import Report


class NightlyReportGetProductJob(Job):
    schedule = "33 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.catalog = CatalogClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            report = Report.from_dict(row)
            reply = self.catalog.get_product({"report_id": report.report_id})
            if reply.get("status") == "failed":
                self.log.warning("get_product failed for %s", report.report_id)
                continue
            done += 1
        self.log.info("get_product: %d done", done)
        return done
