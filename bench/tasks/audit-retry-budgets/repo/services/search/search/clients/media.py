"""Calls to the media service."""
from retrying import Client


class MediaClient(Client):
    name = "media"

    def upload(self, payload):
        return self._call("upload", payload, attempts=1)

    def thumbnail(self, payload):
        return self._call("thumbnail", payload)

    def delete_asset(self, payload):
        reply = self._call("delete_asset", payload)
        return reply.get("data", reply)
