"""Runs each night: brings every open query in line with media."""
from service_base import Job

from ..clients.media import MediaClient
from ..models import Query


class NightlyQueryUploadJob(Job):
    schedule = "37 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.assets = MediaClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            query = Query.from_dict(row)
            reply = self.assets.upload({"query_id": query.query_id})
            if reply.get("status") == "failed":
                self.log.warning("upload failed for %s", query.query_id)
                continue
            done += 1
        self.log.info("upload: %d done", done)
        return done
