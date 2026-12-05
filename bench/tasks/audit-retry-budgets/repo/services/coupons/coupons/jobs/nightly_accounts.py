"""Runs each night: brings every open redemption in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Redemption


class NightlyRedemptionUpdateProfileJob(Job):
    schedule = "55 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.accounts = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            redemption = Redemption.from_dict(row)
            reply = self.accounts.update_profile({"redemption_id": redemption.redemption_id})
            if reply.get("status") == "failed":
                self.log.warning("update_profile failed for %s", redemption.redemption_id)
                continue
            done += 1
        self.log.info("update_profile: %d done", done)
        return done
