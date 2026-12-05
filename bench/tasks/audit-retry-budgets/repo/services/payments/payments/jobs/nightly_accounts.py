"""Runs each night: brings every open payment in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Payment


class NightlyPaymentCloseAccountJob(Job):
    schedule = "9 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.account_service = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            payment = Payment.from_dict(row)
            reply = self.account_service.close_account({"payment_id": payment.payment_id})
            if reply.get("status") == "failed":
                self.log.warning("close_account failed for %s", payment.payment_id)
                continue
            done += 1
        self.log.info("close_account: %d done", done)
        return done
