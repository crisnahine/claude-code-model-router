"""Runs each night: brings every open member in line with notifications."""
from service_base import Job

from ..clients.notifications import NotificationsClient
from ..models import Member


class NightlyMemberSendSmsJob(Job):
    schedule = "48 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.notifications = NotificationsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            member = Member.from_dict(row)
            reply = self.notifications.send_sms({"member_id": member.member_id})
            if reply.get("status") == "failed":
                self.log.warning("send_sms failed for %s", member.member_id)
                continue
            done += 1
        self.log.info("send_sms: %d done", done)
        return done
