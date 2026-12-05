"""Calls to the catalog service."""
from retrying import Client


class CatalogClient(Client):
    name = "catalog"

    def get_product(self, payload):
        reply = self._call("get_product", payload)
        return reply.get("data", reply)

    def list_variants(self, payload):
        reply = self._call("list_variants", payload)
        return reply.get("data", reply)

    def search_products(self, payload):
        reply = self._call("search_products", payload, attempts=1)
        return reply.get("data", reply)

    def get_category(self, payload):
        reply = self._call("get_category", payload)
        return reply.get("data", reply)
