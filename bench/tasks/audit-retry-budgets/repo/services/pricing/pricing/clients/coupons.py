"""Calls to the coupons service."""
from retrying import Client, TransientError, UpstreamUnavailable


class CouponsClient(Client):
    name = "coupons"

    def validate_code(self, payload):
        reply = self._call("validate_code", payload)
        return reply.get("data", reply)

    def redeem(self, payload):
        return self._call("redeem", payload, attempts=1)

    def release_code(self, payload):
        for _ in range(2):
            try:
                return self._call("release_code", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("release_code failed, trying again")
        raise self.unavailable("release_code")
