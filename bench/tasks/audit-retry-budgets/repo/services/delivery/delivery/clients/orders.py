"""Calls to the orders service."""
from retrying import Client, TransientError, UpstreamUnavailable


class OrdersClient(Client):
    name = "orders"

    def get_order(self, payload):
        for _ in range(2):
            try:
                return self._call("get_order", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("get_order failed, trying again")
        raise self.unavailable("get_order")

    def update_status(self, payload):
        return self._call("update_status", payload, timeout_seconds=0.5)

    def list_orders(self, payload):
        reply = self._call("list_orders", payload)
        return reply.get("data", reply)
