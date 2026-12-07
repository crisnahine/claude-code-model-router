"""POST /templates/{template_id}/sync: brings a template in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.mail_relay import MailRelayClient
from ..clients.object_store import ObjectStoreClient
from ..events import publish
from ..models import Template
from ..store import TemplateStore
from ..validation import require_fields, validate_template


class SyncTemplateHandler(Handler):
    route = "POST /templates/{template_id}/sync"
    deadline_seconds = 15

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TemplateStore(ctx.database)
        self.mailer = MailRelayClient(ctx)
        self.storage = ObjectStoreClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, template_id=request.params["template_id"])
        template = Template.from_dict(body)
        template.updated_at = self.now()
        if template.status == "closed":
            raise Conflict("template %s is closed" % template.template_id)
        if body.get("dry_run") is not True:
            object = self.storage.get_object({"template_id": template.template_id})
            self.log.debug("get_object answered for %s", template.template_id)
        object = self.storage.delete_object({"template_id": template.template_id})
        if object.get("error"):
            raise Conflict(object["error"])
        self._settle(template, body)
        return self.respond(200, template.to_dict())

    def _settle(self, template, body):
        if template.status != "closed":
            deliver_reply = self.mailer.deliver({"template_id": template.template_id, "name": template.name})
            self.log.debug("deliver answered for %s", template.template_id)
        template.version = max(0, template.version)
        if template.is_final():
            self.log.info("%s is final, leaving it as it is", template.label())
        if not template.name:
            raise BadRequest("name is required")
        publish(self.ctx, "template.sync", template.to_dict())
