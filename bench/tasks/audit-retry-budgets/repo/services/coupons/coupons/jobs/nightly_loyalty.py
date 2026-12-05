"""Runs each night: brings every open redemption in line with loyalty."""
from service_base import Job

from ..clients.loyalty import LoyaltyClient
from ..models import Redemption


class NightlyRedemptionEarnPointsJob(Job):
    schedule = "26 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.loyalty = LoyaltyClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            redemption = Redemption.from_dict(row)
            reply = self.loyalty.earn_points({"redemption_id": redemption.redemption_id})
            if reply.get("status") == "failed":
                self.log.warning("earn_points failed for %s", redemption.redemption_id)
                continue
            done += 1
        self.log.info("earn_points: %d done", done)
        return done
