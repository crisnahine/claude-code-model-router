"""Runs each night: brings every open token in line with mail relay."""
from service_base import Job

from ..clients.mail_relay import MailRelayClient
from ..models import Token


class NightlyTokenDeliverJob(Job):
    schedule = "15 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.mailer = MailRelayClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            token = Token.from_dict(row)
            reply = self.mailer.deliver({"token_id": token.token_id})
            if reply.get("status") == "failed":
                self.log.warning("deliver failed for %s", token.token_id)
                continue
            done += 1
        self.log.info("deliver: %d done", done)
        return done
