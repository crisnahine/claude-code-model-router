"""Runs each night: brings every open charge in line with payments."""
from service_base import Job

from ..clients.payments import PaymentsClient
from ..models import Charge


class NightlyChargeRefundJob(Job):
    schedule = "47 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.payments = PaymentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            charge = Charge.from_dict(row)
            reply = self.payments.refund({"charge_id": charge.charge_id})
            if reply.get("status") == "failed":
                self.log.warning("refund failed for %s", charge.charge_id)
                continue
            done += 1
        self.log.info("refund: %d done", done)
        return done
