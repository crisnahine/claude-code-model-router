"""Runs each night: brings every open review in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Review


class NightlyReviewUpdateProfileJob(Job):
    schedule = "30 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.accounts = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            review = Review.from_dict(row)
            reply = self.accounts.update_profile({"review_id": review.review_id})
            if reply.get("status") == "failed":
                self.log.warning("update_profile failed for %s", review.review_id)
                continue
            done += 1
        self.log.info("update_profile: %d done", done)
        return done
