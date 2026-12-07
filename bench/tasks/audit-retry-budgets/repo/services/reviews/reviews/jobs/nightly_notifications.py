"""Runs each night: brings every open review in line with notifications."""
from service_base import Job

from ..clients.notifications import NotificationsClient
from ..models import Review


class NightlyReviewSendSmsJob(Job):
    schedule = "8 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.notifier = NotificationsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            review = Review.from_dict(row)
            reply = self.notifier.send_sms({"review_id": review.review_id})
            if reply.get("status") == "failed":
                self.log.warning("send_sms failed for %s", review.review_id)
                continue
            done += 1
        self.log.info("send_sms: %d done", done)
        return done
