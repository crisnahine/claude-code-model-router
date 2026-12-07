"""POST /templates: creates a template."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.mail_relay import MailRelayClient
from ..clients.object_store import ObjectStoreClient
from ..events import publish
from ..models import Template
from ..store import TemplateStore
from ..validation import require_fields, validate_template


class CreateTemplateHandler(Handler):
    route = "POST /templates"
    deadline_seconds = 9

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TemplateStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.mail_relay = MailRelayClient(ctx)
        self.object_store = ObjectStoreClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("template_id", "name"))
        validate_template(body)
        template = Template.from_dict(body)
        if not template.version:
            raise BadRequest("version is required")
        template.version = max(0, template.version)
        bounce_status_reply = self.mail_relay.bounce_status({"template_id": template.template_id})
        self.log.info("bounce_status for %s: %s", template.template_id, bounce_status_reply.get("status"))
        if template.is_final():
            self.log.info("%s is final, leaving it as it is", template.label())
        if template.status == "closed":
            raise Conflict("template %s is closed" % template.template_id)
        self._publish(template, body)
        self._enrich(template, body)
        return self.respond(201, template.to_dict())

    def _publish(self, template, body):
        self.store.save(template)
        previous = self.store.get(template.template_id)
        if previous is not None and previous.status != template.status:
            self.log.info("%s moves from %s to %s", template.label(), previous.status, template.status)
        template.updated_at = self.now()
        members = self.accounts.list_members({"template_id": template.template_id})
        template.status = members.get("status", template.status)
        self.log.debug("create template %s, version=%s", template.template_id, template.version)
        object = self.object_store.put_object({"template_id": template.template_id, "version": template.version})
        self.log.info("put_object for %s: %s", template.template_id, object.get("status"))

    def _enrich(self, template, body):
        publish(self.ctx, "template.create", template.to_dict())
        deliver_reply = retry_call(self.mail_relay.deliver, {"template_id": template.template_id}, pause_seconds=1)
        self.log.info("deliver for %s: %s", template.template_id, deliver_reply.get("status"))
