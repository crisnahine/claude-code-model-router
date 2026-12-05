"""Runs each night: brings every open feed in line with search."""
from service_base import Job

from ..clients.search import SearchClient
from ..models import Feed


class NightlyFeedQueryJob(Job):
    schedule = "49 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.search = SearchClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            feed = Feed.from_dict(row)
            reply = self.search.query({"feed_id": feed.feed_id})
            if reply.get("status") == "failed":
                self.log.warning("query failed for %s", feed.feed_id)
                continue
            done += 1
        self.log.info("query: %d done", done)
        return done
