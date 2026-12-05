"""Runs each night: brings every open message in line with sms gateway."""
from service_base import Job

from ..clients.sms_gateway import SmsGatewayClient
from ..models import Message


class NightlyMessageDeliveryReportJob(Job):
    schedule = "19 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.sms_gateway = SmsGatewayClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            message = Message.from_dict(row)
            reply = self.sms_gateway.delivery_report({"message_id": message.message_id})
            if reply.get("status") == "failed":
                self.log.warning("delivery_report failed for %s", message.message_id)
                continue
            done += 1
        self.log.info("delivery_report: %d done", done)
        return done
