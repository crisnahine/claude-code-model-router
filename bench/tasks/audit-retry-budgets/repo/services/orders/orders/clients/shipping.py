"""Calls to the shipping service."""
from retrying import Client


class ShippingClient(Client):
    name = "shipping"

    def rates(self, payload):
        return self._call("rates", payload)

    def create_label(self, payload):
        return self._call("create_label", payload)

    def track_parcel(self, payload):
        return self._call("track_parcel", payload)
