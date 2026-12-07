"""Calls to the sms gateway provider."""
from retrying import Client, TransientError, UpstreamUnavailable


class SmsGatewayClient(Client):
    name = "sms_gateway"

    def send_text(self, payload):
        reply = self._call("send_text", payload, timeout_seconds=1.5)
        return reply.get("data", reply)

    def delivery_report(self, payload):
        for _ in range(2):
            try:
                return self._call("delivery_report", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("delivery_report failed, trying again")
        raise self.unavailable("delivery_report")
