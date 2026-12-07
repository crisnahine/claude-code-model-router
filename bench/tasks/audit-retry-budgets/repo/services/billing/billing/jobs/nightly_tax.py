"""Runs each night: brings every open charge in line with tax."""
from service_base import Job

from ..clients.tax import TaxClient
from ..models import Charge


class NightlyChargeCalculateJob(Job):
    schedule = "44 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.tax_engine = TaxClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            charge = Charge.from_dict(row)
            reply = self.tax_engine.calculate({"charge_id": charge.charge_id})
            if reply.get("status") == "failed":
                self.log.warning("calculate failed for %s", charge.charge_id)
                continue
            done += 1
        self.log.info("calculate: %d done", done)
        return done
