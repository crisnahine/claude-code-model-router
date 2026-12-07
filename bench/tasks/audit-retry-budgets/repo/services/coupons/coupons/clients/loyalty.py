"""Calls to the loyalty service."""
from retrying import Client, TransientError, UpstreamUnavailable


class LoyaltyClient(Client):
    name = "loyalty"

    def points_balance(self, payload):
        return self._call("points_balance", payload)

    def earn_points(self, payload):
        for _ in range(2):
            try:
                return self._call("earn_points", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("earn_points failed, trying again")
        raise self.unavailable("earn_points")

    def redeem_points(self, payload):
        return self._call("redeem_points", payload)
