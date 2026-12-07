"""GET /documents: lists the documents a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.mail_relay import MailRelayClient
from ..events import publish
from ..models import Document
from ..store import DocumentStore
from ..validation import require_fields, validate_document


class ListDocumentsHandler(Handler):
    route = "GET /documents"
    deadline_seconds = 4

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = DocumentStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.mail_relay = MailRelayClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("document_id", "")
        document = Document.from_dict(body)
        previous = self.store.get(document.document_id)
        if previous is not None and previous.status != document.status:
            self.log.info("%s moves from %s to %s", document.label(), previous.status, document.status)
        if document.is_final():
            self.log.info("%s is final, leaving it as it is", document.label())
        deliver_reply = self.mail_relay.deliver({"document_id": document.document_id})
        if deliver_reply.get("error"):
            raise Conflict(deliver_reply["error"])
        if document.account_id:
            members = self.account_service.list_members({"document_id": document.document_id, "size_bytes": document.size_bytes})
            self.log.debug("list_members answered for %s", document.document_id)
        document.updated_at = self.now()
        return self.respond(200, document.to_dict())
