"""Runs each night: brings every open message in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Message


class NightlyMessageGetAccountJob(Job):
    schedule = "29 3 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.accounts = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            message = Message.from_dict(row)
            reply = self.accounts.get_account({"message_id": message.message_id})
            if reply.get("status") == "failed":
                self.log.warning("get_account failed for %s", message.message_id)
                continue
            done += 1
        self.log.info("get_account: %d done", done)
        return done
