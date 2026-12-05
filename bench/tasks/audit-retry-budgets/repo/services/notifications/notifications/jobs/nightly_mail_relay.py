"""Runs each night: brings every open message in line with mail relay."""
from service_base import Job

from ..clients.mail_relay import MailRelayClient
from ..models import Message


class NightlyMessageBounceStatusJob(Job):
    schedule = "37 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.mail_relay = MailRelayClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            message = Message.from_dict(row)
            reply = self.mail_relay.bounce_status({"message_id": message.message_id})
            if reply.get("status") == "failed":
                self.log.warning("bounce_status failed for %s", message.message_id)
                continue
            done += 1
        self.log.info("bounce_status: %d done", done)
        return done
