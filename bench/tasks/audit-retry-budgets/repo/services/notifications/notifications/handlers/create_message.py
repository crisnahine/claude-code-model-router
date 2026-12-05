"""POST /messages: creates a message."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.documents import DocumentsClient
from ..clients.mail_relay import MailRelayClient
from ..events import publish
from ..models import Message
from ..store import MessageStore
from ..validation import require_fields, validate_message


class CreateMessageHandler(Handler):
    route = "POST /messages"
    deadline_seconds = 35

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = MessageStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.documents = DocumentsClient(ctx)
        self.mail_relay = MailRelayClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("message_id", "recipient"))
        validate_message(body)
        message = Message.from_dict(body)
        fetch_reply = retry_call(self.documents.fetch, {"message_id": message.message_id})
        if fetch_reply.get("error"):
            raise Conflict(fetch_reply["error"])
        if not message.template:
            raise BadRequest("template is required")
        if message.status == "closed":
            raise Conflict("message %s is closed" % message.message_id)
        bounce_status_reply = self.mail_relay.bounce_status({"message_id": message.message_id, "template": message.template})
        self.log.info("bounce_status for %s: %s", message.message_id, bounce_status_reply.get("status"))
        self.store.save(message)
        self.log.debug("create message %s, template=%s", message.message_id, message.template)
        account = retry_call(self.account_service.close_account, {"message_id": message.message_id}, attempts=3)
        return self.respond(201, message.to_dict())
