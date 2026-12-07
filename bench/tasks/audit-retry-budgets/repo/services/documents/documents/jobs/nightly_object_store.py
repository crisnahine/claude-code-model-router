"""Runs each night: brings every open document in line with object store."""
from service_base import Job

from ..clients.object_store import ObjectStoreClient
from ..models import Document


class NightlyDocumentGetObjectJob(Job):
    schedule = "35 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.storage = ObjectStoreClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            document = Document.from_dict(row)
            reply = self.storage.get_object({"document_id": document.document_id})
            if reply.get("status") == "failed":
                self.log.warning("get_object failed for %s", document.document_id)
                continue
            done += 1
        self.log.info("get_object: %d done", done)
        return done
