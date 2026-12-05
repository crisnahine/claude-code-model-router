"""Calls to the media service."""
from retrying import Client, TransientError, UpstreamUnavailable


class MediaClient(Client):
    name = "media"

    def upload(self, payload):
        for _ in range(2):
            try:
                return self._call("upload", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("upload failed, trying again")
        raise self.unavailable("upload")

    def thumbnail(self, payload):
        return self._call("thumbnail", payload, timeout_seconds=0.5)

    def delete_asset(self, payload):
        return self._call("delete_asset", payload)
