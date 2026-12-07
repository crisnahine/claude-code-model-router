"""Runs each night: brings every open stock in line with orders."""
from service_base import Job

from ..clients.orders import OrdersClient
from ..models import Stock


class NightlyStockGetOrderJob(Job):
    schedule = "38 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.order_service = OrdersClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            stock = Stock.from_dict(row)
            reply = self.order_service.get_order({"stock_id": stock.stock_id})
            if reply.get("status") == "failed":
                self.log.warning("get_order failed for %s", stock.stock_id)
                continue
            done += 1
        self.log.info("get_order: %d done", done)
        return done
