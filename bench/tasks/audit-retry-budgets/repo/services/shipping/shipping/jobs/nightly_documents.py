"""Runs each night: brings every open label in line with documents."""
from service_base import Job

from ..clients.documents import DocumentsClient
from ..models import Label


class NightlyLabelRenderPdfJob(Job):
    schedule = "23 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.docs = DocumentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            label = Label.from_dict(row)
            reply = self.docs.render_pdf({"label_id": label.label_id})
            if reply.get("status") == "failed":
                self.log.warning("render_pdf failed for %s", label.label_id)
                continue
            done += 1
        self.log.info("render_pdf: %d done", done)
        return done
