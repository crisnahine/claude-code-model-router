"""Calls to the accounts service."""
from retrying import Client, TransientError, UpstreamUnavailable


class AccountsClient(Client):
    name = "accounts"

    def get_account(self, payload):
        reply = self._call("get_account", payload)
        return reply.get("data", reply)

    def update_profile(self, payload):
        reply = self._call("update_profile", payload)
        return reply.get("data", reply)

    def list_members(self, payload):
        for _ in range(2):
            try:
                return self._call("list_members", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("list_members failed, trying again")
        raise self.unavailable("list_members")

    def close_account(self, payload):
        return self._call("close_account", payload)
