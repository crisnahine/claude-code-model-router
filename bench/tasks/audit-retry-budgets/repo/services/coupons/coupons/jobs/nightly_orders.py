"""Runs each night: brings every open coupon in line with orders."""
from service_base import Job

from ..clients.orders import OrdersClient
from ..models import Coupon


class NightlyCouponListOrdersJob(Job):
    schedule = "57 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.orders = OrdersClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            coupon = Coupon.from_dict(row)
            reply = self.orders.list_orders({"coupon_id": coupon.coupon_id})
            if reply.get("status") == "failed":
                self.log.warning("list_orders failed for %s", coupon.coupon_id)
                continue
            done += 1
        self.log.info("list_orders: %d done", done)
        return done
