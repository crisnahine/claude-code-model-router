"""Calls to the pricing service."""
from retrying import Client


class PricingClient(Client):
    name = "pricing"

    def quote(self, payload):
        return self._call("quote", payload)

    def price_list(self, payload):
        return self._call("price_list", payload)

    def apply_rules(self, payload):
        return self._call("apply_rules", payload)
