"""Runs each night: brings every open slot in line with orders."""
from service_base import Job

from ..clients.orders import OrdersClient
from ..models import Slot


class NightlySlotListOrdersJob(Job):
    schedule = "53 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.order_service = OrdersClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            slot = Slot.from_dict(row)
            reply = self.order_service.list_orders({"slot_id": slot.slot_id})
            if reply.get("status") == "failed":
                self.log.warning("list_orders failed for %s", slot.slot_id)
                continue
            done += 1
        self.log.info("list_orders: %d done", done)
        return done
