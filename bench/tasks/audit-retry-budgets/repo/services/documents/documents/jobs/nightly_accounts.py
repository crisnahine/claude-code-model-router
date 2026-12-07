"""Runs each night: brings every open document in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Document


class NightlyDocumentUpdateProfileJob(Job):
    schedule = "23 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.account_service = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            document = Document.from_dict(row)
            reply = self.account_service.update_profile({"document_id": document.document_id})
            if reply.get("status") == "failed":
                self.log.warning("update_profile failed for %s", document.document_id)
                continue
            done += 1
        self.log.info("update_profile: %d done", done)
        return done
