"""Calls to the pricing service."""
from retrying import Client


class PricingClient(Client):
    name = "pricing"

    def quote(self, payload):
        return self._call("quote", payload)

    def price_list(self, payload):
        reply = self._call("price_list", payload)
        return reply.get("data", reply)

    def apply_rules(self, payload):
        reply = self._call("apply_rules", payload)
        return reply.get("data", reply)
