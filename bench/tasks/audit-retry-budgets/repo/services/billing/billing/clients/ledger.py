"""Calls to the ledger service."""
from retrying import Client


class LedgerClient(Client):
    name = "ledger"

    def post_entry(self, payload):
        return self._call("post_entry", payload, timeout_seconds=1.5)

    def balance(self, payload):
        return self._call("balance", payload)

    def reverse_entry(self, payload):
        reply = self._call("reverse_entry", payload)
        return reply.get("data", reply)
