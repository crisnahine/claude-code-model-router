"""Runs each night: brings every open reminder in line with mail relay."""
from service_base import Job

from ..clients.mail_relay import MailRelayClient
from ..models import Reminder


class NightlyReminderBounceStatusJob(Job):
    schedule = "31 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.mail_relay = MailRelayClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            reminder = Reminder.from_dict(row)
            reply = self.mail_relay.bounce_status({"reminder_id": reminder.reminder_id})
            if reply.get("status") == "failed":
                self.log.warning("bounce_status failed for %s", reminder.reminder_id)
                continue
            done += 1
        self.log.info("bounce_status: %d done", done)
        return done
