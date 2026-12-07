"""Calls to the catalog service."""
from retrying import Client


class CatalogClient(Client):
    name = "catalog"

    def get_product(self, payload):
        return self._call("get_product", payload)

    def list_variants(self, payload):
        return self._call("list_variants", payload, timeout_seconds=1.5)

    def search_products(self, payload):
        return self._call("search_products", payload)

    def get_category(self, payload):
        return self._call("get_category", payload)
