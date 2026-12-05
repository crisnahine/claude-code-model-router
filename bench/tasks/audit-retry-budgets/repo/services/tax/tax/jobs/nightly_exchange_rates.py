"""Runs each night: brings every open filing in line with exchange rates."""
from service_base import Job

from ..clients.exchange_rates import ExchangeRatesClient
from ..models import Filing


class NightlyFilingLatestRatesJob(Job):
    schedule = "24 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.exchange_rates = ExchangeRatesClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            filing = Filing.from_dict(row)
            reply = self.exchange_rates.latest_rates({"filing_id": filing.filing_id})
            if reply.get("status") == "failed":
                self.log.warning("latest_rates failed for %s", filing.filing_id)
                continue
            done += 1
        self.log.info("latest_rates: %d done", done)
        return done
