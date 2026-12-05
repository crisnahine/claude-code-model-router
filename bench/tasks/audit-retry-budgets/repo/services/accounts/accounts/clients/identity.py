"""Calls to the identity service."""
from retrying import Client


class IdentityClient(Client):
    name = "identity"

    def verify_token(self, payload):
        return self._call("verify_token", payload)

    def lookup_user(self, payload):
        reply = self._call("lookup_user", payload)
        return reply.get("data", reply)

    def issue_session(self, payload):
        return self._call("issue_session", payload)
