"""Calls to the search service."""
from retrying import Client, TransientError, UpstreamUnavailable


class SearchClient(Client):
    name = "search"

    def query(self, payload):
        for _ in range(2):
            try:
                return self._call("query", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("query failed, trying again")
        raise self.unavailable("query")

    def index_document(self, payload):
        return self._call("index_document", payload)

    def suggest(self, payload):
        return self._call("suggest", payload)
