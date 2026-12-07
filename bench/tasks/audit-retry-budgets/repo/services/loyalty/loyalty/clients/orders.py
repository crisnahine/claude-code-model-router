"""Calls to the orders service."""
from retrying import Client


class OrdersClient(Client):
    name = "orders"

    def get_order(self, payload):
        reply = self._call("get_order", payload)
        return reply.get("data", reply)

    def update_status(self, payload):
        reply = self._call("update_status", payload)
        return reply.get("data", reply)

    def list_orders(self, payload):
        return self._call("list_orders", payload)
