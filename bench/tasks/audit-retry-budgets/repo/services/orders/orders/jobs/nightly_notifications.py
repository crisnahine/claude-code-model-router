"""Runs each night: brings every open order in line with notifications."""
from service_base import Job

from ..clients.notifications import NotificationsClient
from ..models import Order


class NightlyOrderPushJob(Job):
    schedule = "5 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.notifications = NotificationsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            order = Order.from_dict(row)
            reply = self.notifications.push({"order_id": order.order_id})
            if reply.get("status") == "failed":
                self.log.warning("push failed for %s", order.order_id)
                continue
            done += 1
        self.log.info("push: %d done", done)
        return done
