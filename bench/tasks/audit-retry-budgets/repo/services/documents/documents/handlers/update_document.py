"""PATCH /documents/{document_id}: changes the fields a caller sends on a document."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.mail_relay import MailRelayClient
from ..events import publish
from ..models import Document
from ..store import DocumentStore
from ..validation import require_fields, validate_document


class UpdateDocumentHandler(Handler):
    route = "PATCH /documents/{document_id}"
    deadline_seconds = 40

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = DocumentStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.mailer = MailRelayClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, document_id=request.params["document_id"])
        document = Document.from_dict(body)
        document.updated_at = self.now()
        profile = self.accounts.update_profile({"document_id": document.document_id, "account_id": document.account_id})
        document.status = profile.get("status", document.status)
        deliver_reply = self.mailer.deliver({"document_id": document.document_id})
        if not deliver_reply:
            raise NotFound("no deliver for %s" % document.document_id)
        self.store.save(document)
        previous = self.store.get(document.document_id)
        if previous is not None and previous.status != document.status:
            self.log.info("%s moves from %s to %s", document.label(), previous.status, document.status)
        return self.respond(200, document.to_dict())
