"""Calls to the tax service."""
from retrying import Client


class TaxClient(Client):
    name = "tax"

    def calculate(self, payload):
        return self._call("calculate", payload)

    def validate_vat(self, payload):
        reply = self._call("validate_vat", payload)
        return reply.get("data", reply)

    def rates_for(self, payload):
        reply = self._call("rates_for", payload)
        return reply.get("data", reply)
