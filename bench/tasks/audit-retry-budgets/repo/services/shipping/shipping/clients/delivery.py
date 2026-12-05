"""Calls to the delivery service."""
from retrying import Client, TransientError, UpstreamUnavailable


class DeliveryClient(Client):
    name = "delivery"

    def book_slot(self, payload):
        return self._call("book_slot", payload)

    def cancel_slot(self, payload):
        return self._call("cancel_slot", payload, attempts=1)

    def track(self, payload):
        for _ in range(2):
            try:
                return self._call("track", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("track failed, trying again")
        raise self.unavailable("track")
