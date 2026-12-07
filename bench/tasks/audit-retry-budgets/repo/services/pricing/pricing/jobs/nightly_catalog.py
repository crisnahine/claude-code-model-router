"""Runs each night: brings every open rule in line with catalog."""
from service_base import Job

from ..clients.catalog import CatalogClient
from ..models import Rule


class NightlyRuleListVariantsJob(Job):
    schedule = "30 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.catalog = CatalogClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            rule = Rule.from_dict(row)
            reply = self.catalog.list_variants({"rule_id": rule.rule_id})
            if reply.get("status") == "failed":
                self.log.warning("list_variants failed for %s", rule.rule_id)
                continue
            done += 1
        self.log.info("list_variants: %d done", done)
        return done
