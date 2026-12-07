"""Runs each night: brings every open token in line with sms gateway."""
from service_base import Job

from ..clients.sms_gateway import SmsGatewayClient
from ..models import Token


class NightlyTokenSendTextJob(Job):
    schedule = "17 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.sms = SmsGatewayClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            token = Token.from_dict(row)
            reply = self.sms.send_text({"token_id": token.token_id})
            if reply.get("status") == "failed":
                self.log.warning("send_text failed for %s", token.token_id)
                continue
            done += 1
        self.log.info("send_text: %d done", done)
        return done
