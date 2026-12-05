"""Runs each night: brings every open period in line with documents."""
from service_base import Job

from ..clients.documents import DocumentsClient
from ..models import Period


class NightlyPeriodStoreJob(Job):
    schedule = "54 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.docs = DocumentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            period = Period.from_dict(row)
            reply = self.docs.store({"period_id": period.period_id})
            if reply.get("status") == "failed":
                self.log.warning("store failed for %s", period.period_id)
                continue
            done += 1
        self.log.info("store: %d done", done)
        return done
