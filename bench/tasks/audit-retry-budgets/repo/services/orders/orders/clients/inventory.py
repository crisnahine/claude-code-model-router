"""Calls to the inventory service."""
from retrying import Client, TransientError, UpstreamUnavailable


class InventoryClient(Client):
    name = "inventory"

    def reserve(self, payload):
        for _ in range(2):
            try:
                return self._call("reserve", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("reserve failed, trying again")
        raise self.unavailable("reserve")

    def release(self, payload):
        return self._call("release", payload)

    def stock_level(self, payload):
        reply = self._call("stock_level", payload)
        return reply.get("data", reply)

    def adjust(self, payload):
        return self._call("adjust", payload)
