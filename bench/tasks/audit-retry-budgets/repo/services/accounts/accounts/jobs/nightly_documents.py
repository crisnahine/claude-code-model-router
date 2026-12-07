"""Runs each night: brings every open account in line with documents."""
from service_base import Job

from ..clients.documents import DocumentsClient
from ..models import Account


class NightlyAccountRenderPdfJob(Job):
    schedule = "56 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.docs = DocumentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            account = Account.from_dict(row)
            reply = self.docs.render_pdf({"account_id": account.account_id})
            if reply.get("status") == "failed":
                self.log.warning("render_pdf failed for %s", account.account_id)
                continue
            done += 1
        self.log.info("render_pdf: %d done", done)
        return done
