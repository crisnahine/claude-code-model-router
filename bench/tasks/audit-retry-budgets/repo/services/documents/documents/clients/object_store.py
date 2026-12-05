"""Calls to the object store provider."""
from retrying import Client


class ObjectStoreClient(Client):
    name = "object_store"

    def put_object(self, payload):
        return self._call("put_object", payload)

    def get_object(self, payload):
        return self._call("get_object", payload)

    def delete_object(self, payload):
        return self._call("delete_object", payload)
