"""Calls to the payments service."""
from retrying import Client


class PaymentsClient(Client):
    name = "payments"

    def authorize(self, payload):
        return self._call("authorize", payload)

    def capture(self, payload):
        return self._call("capture", payload)

    def refund(self, payload):
        reply = self._call("refund", payload)
        return reply.get("data", reply)

    def void(self, payload):
        reply = self._call("void", payload)
        return reply.get("data", reply)
