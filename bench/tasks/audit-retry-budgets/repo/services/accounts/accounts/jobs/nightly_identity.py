"""Runs each night: brings every open account in line with identity."""
from service_base import Job

from ..clients.identity import IdentityClient
from ..models import Account


class NightlyAccountIssueSessionJob(Job):
    schedule = "20 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.auth = IdentityClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            account = Account.from_dict(row)
            reply = self.auth.issue_session({"account_id": account.account_id})
            if reply.get("status") == "failed":
                self.log.warning("issue_session failed for %s", account.account_id)
                continue
            done += 1
        self.log.info("issue_session: %d done", done)
        return done
