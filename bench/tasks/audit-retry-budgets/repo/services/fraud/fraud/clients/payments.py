"""Calls to the payments service."""
from retrying import Client


class PaymentsClient(Client):
    name = "payments"

    def authorize(self, payload):
        return self._call("authorize", payload)

    def capture(self, payload):
        reply = self._call("capture", payload)
        return reply.get("data", reply)

    def refund(self, payload):
        return self._call("refund", payload)

    def void(self, payload):
        return self._call("void", payload)
