"""Runs each night: brings every open reminder in line with ledger."""
from service_base import Job

from ..clients.ledger import LedgerClient
from ..models import Reminder


class NightlyReminderBalanceJob(Job):
    schedule = "17 4 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.books = LedgerClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            reminder = Reminder.from_dict(row)
            reply = self.books.balance({"reminder_id": reminder.reminder_id})
            if reply.get("status") == "failed":
                self.log.warning("balance failed for %s", reminder.reminder_id)
                continue
            done += 1
        self.log.info("balance: %d done", done)
        return done
