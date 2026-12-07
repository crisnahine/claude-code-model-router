"""Calls to the tax service."""
from retrying import Client


class TaxClient(Client):
    name = "tax"

    def calculate(self, payload):
        return self._call("calculate", payload, attempts=1)

    def validate_vat(self, payload):
        return self._call("validate_vat", payload)

    def rates_for(self, payload):
        return self._call("rates_for", payload)
