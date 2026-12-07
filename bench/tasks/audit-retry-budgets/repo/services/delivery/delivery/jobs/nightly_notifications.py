"""Runs each night: brings every open route in line with notifications."""
from service_base import Job

from ..clients.notifications import NotificationsClient
from ..models import Route


class NightlyRouteSendSmsJob(Job):
    schedule = "4 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.notifications = NotificationsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            route = Route.from_dict(row)
            reply = self.notifications.send_sms({"route_id": route.route_id})
            if reply.get("status") == "failed":
                self.log.warning("send_sms failed for %s", route.route_id)
                continue
            done += 1
        self.log.info("send_sms: %d done", done)
        return done
