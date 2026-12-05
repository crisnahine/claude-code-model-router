"""Calls to the accounts service."""
from retrying import Client


class AccountsClient(Client):
    name = "accounts"

    def get_account(self, payload):
        return self._call("get_account", payload)

    def update_profile(self, payload):
        return self._call("update_profile", payload)

    def list_members(self, payload):
        reply = self._call("list_members", payload)
        return reply.get("data", reply)

    def close_account(self, payload):
        return self._call("close_account", payload)
