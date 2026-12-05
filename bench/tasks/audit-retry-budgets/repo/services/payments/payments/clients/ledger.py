"""Calls to the ledger service."""
from retrying import Client


class LedgerClient(Client):
    name = "ledger"

    def post_entry(self, payload):
        reply = self._call("post_entry", payload)
        return reply.get("data", reply)

    def balance(self, payload):
        reply = self._call("balance", payload)
        return reply.get("data", reply)

    def reverse_entry(self, payload):
        return self._call("reverse_entry", payload)
