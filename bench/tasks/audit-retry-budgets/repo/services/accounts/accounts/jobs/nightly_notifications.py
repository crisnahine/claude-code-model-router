"""Runs each night: brings every open member in line with notifications."""
from service_base import Job

from ..clients.notifications import NotificationsClient
from ..models import Member


class NightlyMemberPushJob(Job):
    schedule = "14 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.notifications = NotificationsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            member = Member.from_dict(row)
            reply = self.notifications.push({"member_id": member.member_id})
            if reply.get("status") == "failed":
                self.log.warning("push failed for %s", member.member_id)
                continue
            done += 1
        self.log.info("push: %d done", done)
        return done
