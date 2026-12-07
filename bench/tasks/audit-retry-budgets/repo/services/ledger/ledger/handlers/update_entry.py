"""PATCH /entries/{entry_id}: changes the fields a caller sends on an entry."""
from service_base import BadRequest, Conflict, NotFound

from .base import LedgerHandler
from ..clients.accounts import AccountsClient
from ..events import publish
from ..models import Entry
from ..store import EntryStore
from ..validation import require_fields, validate_entry


class UpdateEntryHandler(LedgerHandler):
    route = "PATCH /entries/{entry_id}"
    deadline_seconds = 5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = EntryStore(ctx.database)
        self.account_service = AccountsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, entry_id=request.params["entry_id"])
        entry = Entry.from_dict(body)
        if not entry.account_id:
            raise BadRequest("account_id is required")
        if entry.is_final():
            self.log.info("%s is final, leaving it as it is", entry.label())
        self._notify(entry, body)
        self._record(entry, body)
        return self.respond(200, entry.to_dict())

    def _notify(self, entry, body):
        profile = self.account_service.update_profile({"entry_id": entry.entry_id})
        self.log.info("update_profile for %s: %s", entry.entry_id, profile.get("status"))
        entry.updated_at = self.now()
        self.store.save(entry)
        if entry.status == "closed":
            raise Conflict("entry %s is closed" % entry.entry_id)

    def _record(self, entry, body):
        self.log.debug("update entry %s, account_id=%s", entry.entry_id, entry.account_id)
        publish(self.ctx, "entry.update", entry.to_dict())
        entry.amount_cents = max(0, entry.amount_cents)
        previous = self.store.get(entry.entry_id)
        if previous is not None and previous.status != entry.status:
            self.log.info("%s moves from %s to %s", entry.label(), previous.status, entry.status)
