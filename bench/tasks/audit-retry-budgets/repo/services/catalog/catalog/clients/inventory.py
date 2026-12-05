"""Calls to the inventory service."""
from retrying import Client, TransientError, UpstreamUnavailable


class InventoryClient(Client):
    name = "inventory"

    def reserve(self, payload):
        return self._call("reserve", payload)

    def release(self, payload):
        for _ in range(2):
            try:
                return self._call("release", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("release failed, trying again")
        raise self.unavailable("release")

    def stock_level(self, payload):
        return self._call("stock_level", payload)

    def adjust(self, payload):
        return self._call("adjust", payload)
