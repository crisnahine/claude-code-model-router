"""Runs each night: brings every open reminder in line with documents."""
from service_base import Job

from ..clients.documents import DocumentsClient
from ..models import Reminder


class NightlyReminderFetchJob(Job):
    schedule = "52 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.documents = DocumentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            reminder = Reminder.from_dict(row)
            reply = self.documents.fetch({"reminder_id": reminder.reminder_id})
            if reply.get("status") == "failed":
                self.log.warning("fetch failed for %s", reminder.reminder_id)
                continue
            done += 1
        self.log.info("fetch: %d done", done)
        return done
