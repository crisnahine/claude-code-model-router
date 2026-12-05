"""Calls to the notifications service."""
from retrying import Client


class NotificationsClient(Client):
    name = "notifications"

    def send_email(self, payload):
        reply = self._call("send_email", payload)
        return reply.get("data", reply)

    def send_sms(self, payload):
        reply = self._call("send_sms", payload)
        return reply.get("data", reply)

    def push(self, payload):
        reply = self._call("push", payload)
        return reply.get("data", reply)
