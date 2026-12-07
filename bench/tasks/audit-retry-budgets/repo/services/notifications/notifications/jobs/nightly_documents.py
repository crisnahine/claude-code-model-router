"""Runs each night: brings every open message in line with documents."""
from service_base import Job

from ..clients.documents import DocumentsClient
from ..models import Message


class NightlyMessageFetchJob(Job):
    schedule = "36 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.documents = DocumentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            message = Message.from_dict(row)
            reply = self.documents.fetch({"message_id": message.message_id})
            if reply.get("status") == "failed":
                self.log.warning("fetch failed for %s", message.message_id)
                continue
            done += 1
        self.log.info("fetch: %d done", done)
        return done
