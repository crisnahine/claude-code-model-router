"""Calls to the billing service."""
from retrying import Client, TransientError, UpstreamUnavailable


class BillingClient(Client):
    name = "billing"

    def create_charge(self, payload):
        return self._call("create_charge", payload)

    def get_balance(self, payload):
        for _ in range(2):
            try:
                return self._call("get_balance", payload, attempts=1)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("get_balance failed, trying again")
        raise self.unavailable("get_balance")

    def list_charges(self, payload):
        reply = self._call("list_charges", payload)
        return reply.get("data", reply)

    def apply_credit(self, payload):
        reply = self._call("apply_credit", payload)
        return reply.get("data", reply)
