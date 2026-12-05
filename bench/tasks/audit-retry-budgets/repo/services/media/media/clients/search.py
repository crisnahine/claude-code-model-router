"""Calls to the search service."""
from retrying import Client


class SearchClient(Client):
    name = "search"

    def query(self, payload):
        return self._call("query", payload)

    def index_document(self, payload):
        return self._call("index_document", payload)

    def suggest(self, payload):
        reply = self._call("suggest", payload)
        return reply.get("data", reply)
