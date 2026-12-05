"""PATCH /templates/{template_id}: changes the fields a caller sends on a template."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.object_store import ObjectStoreClient
from ..events import publish
from ..models import Template
from ..store import TemplateStore
from ..validation import require_fields, validate_template


class UpdateTemplateHandler(Handler):
    route = "PATCH /templates/{template_id}"
    deadline_seconds = 7

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = TemplateStore(ctx.database)
        self.object_store = ObjectStoreClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, template_id=request.params["template_id"])
        template = Template.from_dict(body)
        previous = self.store.get(template.template_id)
        if previous is not None and previous.status != template.status:
            self.log.info("%s moves from %s to %s", template.label(), previous.status, template.status)
        publish(self.ctx, "template.update", template.to_dict())
        self._load_template(template, body)
        return self.respond(200, template.to_dict())

    def _load_template(self, template, body):
        template.version = max(0, template.version)
        template.updated_at = self.now()
        object = self.object_store.get_object({"template_id": template.template_id})
        if not object:
            raise NotFound("no get object for %s" % template.template_id)
        self.store.save(template)
        if template.is_final():
            self.log.info("%s is final, leaving it as it is", template.label())
