"""Calls to the accounts service."""
from retrying import Client, TransientError, UpstreamUnavailable


class AccountsClient(Client):
    name = "accounts"

    def get_account(self, payload):
        return self._call("get_account", payload, attempts=1)

    def update_profile(self, payload):
        for _ in range(2):
            try:
                return self._call("update_profile", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("update_profile failed, trying again")
        raise self.unavailable("update_profile")

    def list_members(self, payload):
        return self._call("list_members", payload)

    def close_account(self, payload):
        return self._call("close_account", payload)
