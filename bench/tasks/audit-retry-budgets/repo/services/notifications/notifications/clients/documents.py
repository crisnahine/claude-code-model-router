"""Calls to the documents service."""
from retrying import Client


class DocumentsClient(Client):
    name = "documents"

    def render_pdf(self, payload):
        return self._call("render_pdf", payload)

    def store(self, payload):
        return self._call("store", payload)

    def fetch(self, payload):
        reply = self._call("fetch", payload, attempts=1)
        return reply.get("data", reply)
