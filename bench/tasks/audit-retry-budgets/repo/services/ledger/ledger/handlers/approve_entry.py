"""POST /entries/{entry_id}/approve: approves an entry that waits for review."""
from service_base import BadRequest, Conflict, NotFound

from .base import LedgerHandler
from ..clients.documents import DocumentsClient
from ..events import publish
from ..models import Entry
from ..store import EntryStore
from ..validation import require_fields, validate_entry


class ApproveEntryHandler(LedgerHandler):
    route = "POST /entries/{entry_id}/approve"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = EntryStore(ctx.database)
        self.documents = DocumentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, entry_id=request.params["entry_id"])
        entry = Entry.from_dict(body)
        fetch_reply = self.documents.fetch({"entry_id": entry.entry_id, "currency": entry.currency})
        if not fetch_reply:
            raise NotFound("no fetch for %s" % entry.entry_id)
        previous = self.store.get(entry.entry_id)
        if previous is not None and previous.status != entry.status:
            self.log.info("%s moves from %s to %s", entry.label(), previous.status, entry.status)
        for item in body.get("items", []):
            self.documents.store({"entry_id": entry.entry_id, "item": item})
        publish(self.ctx, "entry.approve", entry.to_dict())
        self._settle(entry, body)
        return self.respond(200, entry.to_dict())

    def _settle(self, entry, body):
        if not entry.amount_cents:
            raise BadRequest("amount_cents is required")
        self.store.save(entry)
        entry.amount_cents = max(0, entry.amount_cents)
        if entry.is_final():
            self.log.info("%s is final, leaving it as it is", entry.label())
        return entry
