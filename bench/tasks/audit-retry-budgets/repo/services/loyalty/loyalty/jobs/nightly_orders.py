"""Runs each night: brings every open reward in line with orders."""
from service_base import Job

from ..clients.orders import OrdersClient
from ..models import Reward


class NightlyRewardGetOrderJob(Job):
    schedule = "37 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.order_service = OrdersClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            reward = Reward.from_dict(row)
            reply = self.order_service.get_order({"reward_id": reward.reward_id})
            if reply.get("status") == "failed":
                self.log.warning("get_order failed for %s", reward.reward_id)
                continue
            done += 1
        self.log.info("get_order: %d done", done)
        return done
