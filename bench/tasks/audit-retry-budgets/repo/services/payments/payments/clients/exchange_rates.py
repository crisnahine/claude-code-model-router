"""Calls to the exchange rates provider."""
from retrying import Client


class ExchangeRatesClient(Client):
    name = "exchange_rates"

    def convert(self, payload):
        return self._call("convert", payload)

    def latest_rates(self, payload):
        reply = self._call("latest_rates", payload)
        return reply.get("data", reply)
