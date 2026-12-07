"""Calls to the fraud service."""
from retrying import Client, TransientError, UpstreamUnavailable


class FraudClient(Client):
    name = "fraud"

    def score_order(self, payload):
        for _ in range(2):
            try:
                return self._call("score_order", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("score_order failed, trying again")
        raise self.unavailable("score_order")

    def report_chargeback(self, payload):
        return self._call("report_chargeback", payload)

    def review_status(self, payload):
        return self._call("review_status", payload)
