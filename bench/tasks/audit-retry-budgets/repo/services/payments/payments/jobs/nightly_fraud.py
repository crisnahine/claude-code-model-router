"""Runs each night: brings every open payout in line with fraud."""
from service_base import Job

from ..clients.fraud import FraudClient
from ..models import Payout


class NightlyPayoutScoreOrderJob(Job):
    schedule = "21 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.fraud = FraudClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            payout = Payout.from_dict(row)
            reply = self.fraud.score_order({"payout_id": payout.payout_id})
            if reply.get("status") == "failed":
                self.log.warning("score_order failed for %s", payout.payout_id)
                continue
            done += 1
        self.log.info("score_order: %d done", done)
        return done
