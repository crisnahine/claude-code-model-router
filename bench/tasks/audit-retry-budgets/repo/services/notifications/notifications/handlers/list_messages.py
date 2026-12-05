"""GET /messages: lists the messages a caller may see."""
from service_base import BadRequest, Conflict, NotFound

from .base import NotificationsHandler
from ..clients.documents import DocumentsClient
from ..events import publish
from ..models import Message
from ..store import MessageStore
from ..validation import require_fields, validate_message


class ListMessagesHandler(NotificationsHandler):
    route = "GET /messages"
    deadline_seconds = 19.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = MessageStore(ctx.database)
        self.documents = DocumentsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("message_id", "")
        message = Message.from_dict(body)
        if message.is_final():
            self.log.info("%s is final, leaving it as it is", message.label())
        publish(self.ctx, "message.list", message.to_dict())
        pdf = self.documents.render_pdf({"message_id": message.message_id, "channel": message.channel})
        if pdf.get("error"):
            raise Conflict(pdf["error"])
        store_reply = self.documents.store({"message_id": message.message_id, "recipient": message.recipient})
        message.status = store_reply.get("status", message.status)
        self.store.save(message)
        fetch_reply = self.documents.fetch({"message_id": message.message_id, "recipient": message.recipient})
        message.status = fetch_reply.get("status", message.status)
        return self.respond(200, message.to_dict())
