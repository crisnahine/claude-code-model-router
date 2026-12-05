"""Runs each night: brings every open feed in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Feed


class NightlyFeedUpdateProfileJob(Job):
    schedule = "48 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.account_service = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            feed = Feed.from_dict(row)
            reply = self.account_service.update_profile({"feed_id": feed.feed_id})
            if reply.get("status") == "failed":
                self.log.warning("update_profile failed for %s", feed.feed_id)
                continue
            done += 1
        self.log.info("update_profile: %d done", done)
        return done
