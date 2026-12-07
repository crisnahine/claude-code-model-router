"""Calls to the documents service."""
from retrying import Client


class DocumentsClient(Client):
    name = "documents"

    def render_pdf(self, payload):
        reply = self._call("render_pdf", payload)
        return reply.get("data", reply)

    def store(self, payload):
        reply = self._call("store", payload)
        return reply.get("data", reply)

    def fetch(self, payload):
        reply = self._call("fetch", payload)
        return reply.get("data", reply)
