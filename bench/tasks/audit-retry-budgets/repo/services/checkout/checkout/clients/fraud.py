"""Calls to the fraud service."""
from retrying import Client, TransientError, UpstreamUnavailable


class FraudClient(Client):
    name = "fraud"

    def score_order(self, payload):
        return self._call("score_order", payload)

    def report_chargeback(self, payload):
        for _ in range(2):
            try:
                return self._call("report_chargeback", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("report_chargeback failed, trying again")
        raise self.unavailable("report_chargeback")

    def review_status(self, payload):
        return self._call("review_status", payload)
