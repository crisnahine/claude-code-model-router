"""Calls to the mail relay provider."""
from retrying import Client, TransientError, UpstreamUnavailable


class MailRelayClient(Client):
    name = "mail_relay"

    def deliver(self, payload):
        return self._call("deliver", payload)

    def bounce_status(self, payload):
        for _ in range(2):
            try:
                return self._call("bounce_status", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("bounce_status failed, trying again")
        raise self.unavailable("bounce_status")
