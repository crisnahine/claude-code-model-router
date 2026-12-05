"""Runs each night: brings every open case in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Case


class NightlyCaseUpdateProfileJob(Job):
    schedule = "12 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.account_service = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            case = Case.from_dict(row)
            reply = self.account_service.update_profile({"case_id": case.case_id})
            if reply.get("status") == "failed":
                self.log.warning("update_profile failed for %s", case.case_id)
                continue
            done += 1
        self.log.info("update_profile: %d done", done)
        return done
