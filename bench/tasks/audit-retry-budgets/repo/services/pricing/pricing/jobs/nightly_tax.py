"""Runs each night: brings every open rule in line with tax."""
from service_base import Job

from ..clients.tax import TaxClient
from ..models import Rule


class NightlyRuleCalculateJob(Job):
    schedule = "55 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.tax = TaxClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            rule = Rule.from_dict(row)
            reply = self.tax.calculate({"rule_id": rule.rule_id})
            if reply.get("status") == "failed":
                self.log.warning("calculate failed for %s", rule.rule_id)
                continue
            done += 1
        self.log.info("calculate: %d done", done)
        return done
