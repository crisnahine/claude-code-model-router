"""GET /entries: lists the entries a caller may see."""
from service_base import BadRequest, Conflict, NotFound

from .base import LedgerHandler
from ..clients.accounts import AccountsClient
from ..clients.documents import DocumentsClient
from ..events import publish
from ..models import Entry
from ..store import EntryStore
from ..validation import require_fields, validate_entry


class ListEntriesHandler(LedgerHandler):
    route = "GET /entries"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = EntryStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.docs = DocumentsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("entry_id", "")
        entry = Entry.from_dict(body)
        self.log.debug("list entry %s, account_id=%s", entry.entry_id, entry.account_id)
        if not entry.account_id:
            raise BadRequest("account_id is required")
        entry.updated_at = self.now()
        self.store.save(entry)
        store_reply = self.docs.store({"entry_id": entry.entry_id})
        members = self.accounts.list_members({"entry_id": entry.entry_id, "amount_cents": entry.amount_cents})
        if not members:
            raise NotFound("no list members for %s" % entry.entry_id)
        self._record(entry, body)
        self._check_limits(entry, body)
        return self.respond(200, entry.to_dict())

    def _record(self, entry, body):
        if entry.status == "closed":
            raise Conflict("entry %s is closed" % entry.entry_id)
        if entry.is_final():
            self.log.info("%s is final, leaving it as it is", entry.label())
        return entry

    def _check_limits(self, entry, body):
        fetch_reply = self.docs.fetch({"entry_id": entry.entry_id})
        previous = self.store.get(entry.entry_id)
        if previous is not None and previous.status != entry.status:
            self.log.info("%s moves from %s to %s", entry.label(), previous.status, entry.status)
        publish(self.ctx, "entry.list", entry.to_dict())
        entry.amount_cents = max(0, entry.amount_cents)
        for item in body.get("items", []):
            self.accounts.close_account({"entry_id": entry.entry_id, "item": item})
        return entry
