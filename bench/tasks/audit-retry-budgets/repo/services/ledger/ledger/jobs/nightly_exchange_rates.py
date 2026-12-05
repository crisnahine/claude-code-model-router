"""Runs each night: brings every open period in line with exchange rates."""
from service_base import Job

from ..clients.exchange_rates import ExchangeRatesClient
from ..models import Period


class NightlyPeriodConvertJob(Job):
    schedule = "42 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.fx = ExchangeRatesClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            period = Period.from_dict(row)
            reply = self.fx.convert({"period_id": period.period_id})
            if reply.get("status") == "failed":
                self.log.warning("convert failed for %s", period.period_id)
                continue
            done += 1
        self.log.info("convert: %d done", done)
        return done
