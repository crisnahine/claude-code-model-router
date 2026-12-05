"""Runs each night: brings every open account in line with billing."""
from service_base import Job

from ..clients.billing import BillingClient
from ..models import Account


class NightlyAccountCreateChargeJob(Job):
    schedule = "57 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.billing = BillingClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            account = Account.from_dict(row)
            reply = self.billing.create_charge({"account_id": account.account_id})
            if reply.get("status") == "failed":
                self.log.warning("create_charge failed for %s", account.account_id)
                continue
            done += 1
        self.log.info("create_charge: %d done", done)
        return done
