"""Calls to the inventory service."""
from retrying import Client


class InventoryClient(Client):
    name = "inventory"

    def reserve(self, payload):
        reply = self._call("reserve", payload)
        return reply.get("data", reply)

    def release(self, payload):
        return self._call("release", payload, attempts=1)

    def stock_level(self, payload):
        return self._call("stock_level", payload)

    def adjust(self, payload):
        return self._call("adjust", payload)
