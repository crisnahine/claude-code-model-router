"""Calls to the geo service."""
from retrying import Client, TransientError, UpstreamUnavailable


class GeoClient(Client):
    name = "geo"

    def geocode(self, payload):
        reply = self._call("geocode", payload)
        return reply.get("data", reply)

    def reverse_geocode(self, payload):
        for _ in range(2):
            try:
                return self._call("reverse_geocode", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("reverse_geocode failed, trying again")
        raise self.unavailable("reverse_geocode")

    def distance(self, payload):
        return self._call("distance", payload)
