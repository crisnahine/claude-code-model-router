"""Runs each night: brings every open document in line with mail relay."""
from service_base import Job

from ..clients.mail_relay import MailRelayClient
from ..models import Document


class NightlyDocumentDeliverJob(Job):
    schedule = "39 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.mailer = MailRelayClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            document = Document.from_dict(row)
            reply = self.mailer.deliver({"document_id": document.document_id})
            if reply.get("status") == "failed":
                self.log.warning("deliver failed for %s", document.document_id)
                continue
            done += 1
        self.log.info("deliver: %d done", done)
        return done
