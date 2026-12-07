"""Calls to the sms gateway provider."""
from retrying import Client


class SmsGatewayClient(Client):
    name = "sms_gateway"

    def send_text(self, payload):
        return self._call("send_text", payload, attempts=1)

    def delivery_report(self, payload):
        return self._call("delivery_report", payload, attempts=1)
