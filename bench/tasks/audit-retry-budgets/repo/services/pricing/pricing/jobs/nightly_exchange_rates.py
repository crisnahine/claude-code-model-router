"""Runs each night: brings every open rule in line with exchange rates."""
from service_base import Job

from ..clients.exchange_rates import ExchangeRatesClient
from ..models import Rule


class NightlyRuleLatestRatesJob(Job):
    schedule = "12 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.fx = ExchangeRatesClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            rule = Rule.from_dict(row)
            reply = self.fx.latest_rates({"rule_id": rule.rule_id})
            if reply.get("status") == "failed":
                self.log.warning("latest_rates failed for %s", rule.rule_id)
                continue
            done += 1
        self.log.info("latest_rates: %d done", done)
        return done
