"""Calls to the coupons service."""
from retrying import Client


class CouponsClient(Client):
    name = "coupons"

    def validate_code(self, payload):
        reply = self._call("validate_code", payload, timeout_seconds=1)
        return reply.get("data", reply)

    def redeem(self, payload):
        reply = self._call("redeem", payload)
        return reply.get("data", reply)

    def release_code(self, payload):
        return self._call("release_code", payload)
