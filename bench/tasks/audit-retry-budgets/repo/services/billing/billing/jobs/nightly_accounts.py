"""Runs each night: brings every open charge in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Charge


class NightlyChargeListMembersJob(Job):
    schedule = "4 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.account_service = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            charge = Charge.from_dict(row)
            reply = self.account_service.list_members({"charge_id": charge.charge_id})
            if reply.get("status") == "failed":
                self.log.warning("list_members failed for %s", charge.charge_id)
                continue
            done += 1
        self.log.info("list_members: %d done", done)
        return done
