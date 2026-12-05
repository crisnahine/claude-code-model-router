"""Calls to the documents service."""
from retrying import Client


class DocumentsClient(Client):
    name = "documents"

    def render_pdf(self, payload):
        reply = self._call("render_pdf", payload, timeout_seconds=0.5)
        return reply.get("data", reply)

    def store(self, payload):
        return self._call("store", payload, timeout_seconds=1)

    def fetch(self, payload):
        return self._call("fetch", payload)
