"""Runs each night: brings every open label in line with delivery."""
from service_base import Job

from ..clients.delivery import DeliveryClient
from ..models import Label


class NightlyLabelCancelSlotJob(Job):
    schedule = "39 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.delivery = DeliveryClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            label = Label.from_dict(row)
            reply = self.delivery.cancel_slot({"label_id": label.label_id})
            if reply.get("status") == "failed":
                self.log.warning("cancel_slot failed for %s", label.label_id)
                continue
            done += 1
        self.log.info("cancel_slot: %d done", done)
        return done
