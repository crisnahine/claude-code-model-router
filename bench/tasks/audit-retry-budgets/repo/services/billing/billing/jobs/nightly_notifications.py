"""Runs each night: brings every open charge in line with notifications."""
from service_base import Job

from ..clients.notifications import NotificationsClient
from ..models import Charge


class NightlyChargeSendEmailJob(Job):
    schedule = "55 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.notifications = NotificationsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            charge = Charge.from_dict(row)
            reply = self.notifications.send_email({"charge_id": charge.charge_id})
            if reply.get("status") == "failed":
                self.log.warning("send_email failed for %s", charge.charge_id)
                continue
            done += 1
        self.log.info("send_email: %d done", done)
        return done
