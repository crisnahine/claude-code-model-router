"""Calls to the tax service."""
from retrying import Client, TransientError, UpstreamUnavailable


class TaxClient(Client):
    name = "tax"

    def calculate(self, payload):
        for _ in range(2):
            try:
                return self._call("calculate", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("calculate failed, trying again")
        raise self.unavailable("calculate")

    def validate_vat(self, payload):
        return self._call("validate_vat", payload)

    def rates_for(self, payload):
        for _ in range(2):
            try:
                return self._call("rates_for", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("rates_for failed, trying again")
        raise self.unavailable("rates_for")
