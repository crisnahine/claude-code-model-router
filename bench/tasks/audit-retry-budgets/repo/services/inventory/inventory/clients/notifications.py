"""Calls to the notifications service."""
from retrying import Client, TransientError, UpstreamUnavailable


class NotificationsClient(Client):
    name = "notifications"

    def send_email(self, payload):
        for _ in range(2):
            try:
                return self._call("send_email", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("send_email failed, trying again")
        raise self.unavailable("send_email")

    def send_sms(self, payload):
        reply = self._call("send_sms", payload)
        return reply.get("data", reply)

    def push(self, payload):
        reply = self._call("push", payload)
        return reply.get("data", reply)
