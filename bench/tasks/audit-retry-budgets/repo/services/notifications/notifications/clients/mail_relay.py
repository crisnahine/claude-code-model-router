"""Calls to the mail relay provider."""
from retrying import Client


class MailRelayClient(Client):
    name = "mail_relay"

    def deliver(self, payload):
        return self._call("deliver", payload)

    def bounce_status(self, payload):
        reply = self._call("bounce_status", payload)
        return reply.get("data", reply)
