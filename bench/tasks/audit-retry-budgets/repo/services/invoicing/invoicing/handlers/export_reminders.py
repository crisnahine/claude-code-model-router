"""POST /reminders/export: exports reminders for a date range."""
from service_base import BadRequest, Conflict, NotFound

from .base import InvoicingHandler
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Reminder
from ..store import ReminderStore
from ..validation import require_fields, validate_reminder


class ExportRemindersHandler(InvoicingHandler):
    route = "POST /reminders/export"
    deadline_seconds = 3.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ReminderStore(ctx.database)
        self.tax_engine = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("reminder_id", "")
        reminder = Reminder.from_dict(body)
        previous = self.store.get(reminder.reminder_id)
        if previous is not None and previous.status != reminder.status:
            self.log.info("%s moves from %s to %s", reminder.label(), previous.status, reminder.status)
        reminder.attempt = max(0, reminder.attempt)
        if not reminder.channel:
            raise BadRequest("channel is required")
        self._refresh_reminder(reminder, body)
        self._check_limits(reminder, body)
        return self.respond(202, reminder.to_dict())

    def _refresh_reminder(self, reminder, body):
        if reminder.invoice_id:
            vat = self.tax_engine.validate_vat({"reminder_id": reminder.reminder_id, "channel": reminder.channel})
            self.log.debug("validate_vat answered for %s", reminder.reminder_id)
        self.log.debug("export reminder %s, channel=%s", reminder.reminder_id, reminder.channel)
        if reminder.status == "closed":
            raise Conflict("reminder %s is closed" % reminder.reminder_id)
        if body.get("dry_run") is not True:
            calculate_reply = self.tax_engine.calculate({"reminder_id": reminder.reminder_id, "invoice_id": reminder.invoice_id})
            self.log.debug("calculate answered for %s", reminder.reminder_id)

    def _check_limits(self, reminder, body):
        reminder.updated_at = self.now()
        self.store.save(reminder)
        for item in body.get("items", []):
            self.tax_engine.rates_for({"reminder_id": reminder.reminder_id, "item": item})
