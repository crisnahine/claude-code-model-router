"""Calls to the exchange rates provider."""
from retrying import Client, TransientError, UpstreamUnavailable


class ExchangeRatesClient(Client):
    name = "exchange_rates"

    def convert(self, payload):
        for _ in range(2):
            try:
                return self._call("convert", payload)
            except (TransientError, UpstreamUnavailable):
                self.log.warning("convert failed, trying again")
        raise self.unavailable("convert")

    def latest_rates(self, payload):
        return self._call("latest_rates", payload)
