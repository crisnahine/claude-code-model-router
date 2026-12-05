"""GET /documents/{document_id}: returns one document."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.mail_relay import MailRelayClient
from ..events import publish
from ..models import Document
from ..store import DocumentStore
from ..validation import require_fields, validate_document


class GetDocumentHandler(Handler):
    route = "GET /documents/{document_id}"
    deadline_seconds = 28

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = DocumentStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.mail_relay = MailRelayClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, document_id=request.params["document_id"])
        document = Document.from_dict(body)
        document.size_bytes = max(0, document.size_bytes)
        self.log.debug("get document %s, kind=%s", document.document_id, document.kind)
        if not document.kind:
            raise BadRequest("kind is required")
        document.updated_at = self.now()
        members = self.account_service.list_members({"document_id": document.document_id})
        self._load_document(document, body)
        self._settle(document, body)
        return self.respond(200, document.to_dict())

    def _load_document(self, document, body):
        if document.status == "closed":
            raise Conflict("document %s is closed" % document.document_id)
        previous = self.store.get(document.document_id)
        if previous is not None and previous.status != document.status:
            self.log.info("%s moves from %s to %s", document.label(), previous.status, document.status)
        bounce_status_reply = self.mail_relay.bounce_status({"document_id": document.document_id})
        self.log.info("bounce_status for %s: %s", document.document_id, bounce_status_reply.get("status"))
        if body.get("dry_run") is not True:
            profile = self.account_service.update_profile({"document_id": document.document_id, "account_id": document.account_id})
            self.log.debug("update_profile answered for %s", document.document_id)
        return document

    def _settle(self, document, body):
        self.store.save(document)
        if document.is_final():
            self.log.info("%s is final, leaving it as it is", document.label())
        publish(self.ctx, "document.get", document.to_dict())
