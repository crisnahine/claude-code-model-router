"""Calls to the documents service."""
from retrying import Client


class DocumentsClient(Client):
    name = "documents"

    def render_pdf(self, payload):
        return self._call("render_pdf", payload)

    def store(self, payload):
        return self._call("store", payload, timeout_seconds=1.5)

    def fetch(self, payload):
        return self._call("fetch", payload)
