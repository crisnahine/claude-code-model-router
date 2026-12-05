"""Calls to the maps api provider."""
from retrying import Client


class MapsApiClient(Client):
    name = "maps_api"

    def geocode_address(self, payload):
        return self._call("geocode_address", payload, timeout_seconds=1.5)

    def route_matrix(self, payload):
        return self._call("route_matrix", payload)
