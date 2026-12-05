"""Calls to the billing service."""
from retrying import Client, TransientError, UpstreamUnavailable


class BillingClient(Client):
    name = "billing"

    def create_charge(self, payload):
        for _ in range(2):
            try:
                return self._call("create_charge", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("create_charge failed, trying again")
        raise self.unavailable("create_charge")

    def get_balance(self, payload):
        return self._call("get_balance", payload)

    def list_charges(self, payload):
        return self._call("list_charges", payload)

    def apply_credit(self, payload):
        for _ in range(2):
            try:
                return self._call("apply_credit", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("apply_credit failed, trying again")
        raise self.unavailable("apply_credit")
