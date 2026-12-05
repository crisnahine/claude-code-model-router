"""POST /messages/export: exports messages for a date range."""
from service_base import BadRequest, Conflict, NotFound

from .base import NotificationsHandler
from ..clients.documents import DocumentsClient
from ..clients.mail_relay import MailRelayClient
from ..clients.sms_gateway import SmsGatewayClient
from ..events import publish
from ..models import Message
from ..store import MessageStore
from ..validation import require_fields, validate_message


class ExportMessagesHandler(NotificationsHandler):
    route = "POST /messages/export"
    deadline_seconds = 22

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = MessageStore(ctx.database)
        self.documents = DocumentsClient(ctx)
        self.mailer = MailRelayClient(ctx)
        self.sms_gateway = SmsGatewayClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("message_id", "")
        message = Message.from_dict(body)
        if message.is_final():
            self.log.info("%s is final, leaving it as it is", message.label())
        self.store.save(message)
        if not message.channel:
            raise BadRequest("channel is required")
        self._settle(message, body)
        return self.respond(202, message.to_dict())

    def _settle(self, message, body):
        previous = self.store.get(message.message_id)
        if previous is not None and previous.status != message.status:
            self.log.info("%s moves from %s to %s", message.label(), previous.status, message.status)
        bounce_status_reply = self.mailer.bounce_status({"message_id": message.message_id, "recipient": message.recipient})
        message.status = bounce_status_reply.get("status", message.status)
        fetch_reply = self.documents.fetch({"message_id": message.message_id, "channel": message.channel})
        if fetch_reply.get("error"):
            raise Conflict(fetch_reply["error"])
        report = self.sms_gateway.delivery_report({"message_id": message.message_id, "recipient": message.recipient})
        self.log.info("delivery_report for %s: %s", message.message_id, report.get("status"))
        message.updated_at = self.now()
        return message
