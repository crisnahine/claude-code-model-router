"""Runs each night: brings every open entry in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Entry


class NightlyEntryGetAccountJob(Job):
    schedule = "53 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.accounts = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            entry = Entry.from_dict(row)
            reply = self.accounts.get_account({"entry_id": entry.entry_id})
            if reply.get("status") == "failed":
                self.log.warning("get_account failed for %s", entry.entry_id)
                continue
            done += 1
        self.log.info("get_account: %d done", done)
        return done
