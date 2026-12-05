"""Runs each night: brings every open transfer in line with notifications."""
from service_base import Job

from ..clients.notifications import NotificationsClient
from ..models import Transfer


class NightlyTransferSendSmsJob(Job):
    schedule = "42 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.notifier = NotificationsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            transfer = Transfer.from_dict(row)
            reply = self.notifier.send_sms({"transfer_id": transfer.transfer_id})
            if reply.get("status") == "failed":
                self.log.warning("send_sms failed for %s", transfer.transfer_id)
                continue
            done += 1
        self.log.info("send_sms: %d done", done)
        return done
