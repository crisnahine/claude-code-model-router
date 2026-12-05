"""Calls to the notifications service."""
from retrying import Client


class NotificationsClient(Client):
    name = "notifications"

    def send_email(self, payload):
        return self._call("send_email", payload)

    def send_sms(self, payload):
        reply = self._call("send_sms", payload)
        return reply.get("data", reply)

    def push(self, payload):
        return self._call("push", payload)
