"""Calls to the catalog service."""
from retrying import Client, TransientError, UpstreamUnavailable


class CatalogClient(Client):
    name = "catalog"

    def get_product(self, payload):
        for _ in range(2):
            try:
                return self._call("get_product", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("get_product failed, trying again")
        raise self.unavailable("get_product")

    def list_variants(self, payload):
        return self._call("list_variants", payload)

    def search_products(self, payload):
        reply = self._call("search_products", payload, attempts=1)
        return reply.get("data", reply)

    def get_category(self, payload):
        return self._call("get_category", payload)
