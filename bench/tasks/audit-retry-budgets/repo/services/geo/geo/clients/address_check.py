"""Calls to the address check provider."""
from retrying import Client


class AddressCheckClient(Client):
    name = "address_check"

    def verify_address(self, payload):
        reply = self._call("verify_address", payload)
        return reply.get("data", reply)

    def normalize(self, payload):
        return self._call("normalize", payload)
