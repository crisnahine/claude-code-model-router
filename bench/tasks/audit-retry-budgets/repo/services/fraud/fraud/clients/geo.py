"""Calls to the geo service."""
from retrying import Client


class GeoClient(Client):
    name = "geo"

    def geocode(self, payload):
        reply = self._call("geocode", payload)
        return reply.get("data", reply)

    def reverse_geocode(self, payload):
        return self._call("reverse_geocode", payload)

    def distance(self, payload):
        return self._call("distance", payload)
