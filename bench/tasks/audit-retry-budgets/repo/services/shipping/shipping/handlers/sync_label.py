"""POST /labels/{label_id}/sync: brings a label in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.delivery import DeliveryClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Label
from ..store import LabelStore
from ..validation import require_fields, validate_label


class SyncLabelHandler(Handler):
    route = "POST /labels/{label_id}/sync"
    deadline_seconds = 22

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = LabelStore(ctx.database)
        self.dispatch = DeliveryClient(ctx)
        self.locator = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, label_id=request.params["label_id"])
        label = Label.from_dict(body)
        if label.status == "closed":
            raise Conflict("label %s is closed" % label.label_id)
        label.updated_at = self.now()
        geocode_reply = self.locator.geocode({"label_id": label.label_id, "format": label.format})
        if geocode_reply.get("error"):
            raise Conflict(geocode_reply["error"])
        previous = self.store.get(label.label_id)
        if previous is not None and previous.status != label.status:
            self.log.info("%s moves from %s to %s", label.label(), previous.status, label.status)
        publish(self.ctx, "label.sync", label.to_dict())
        self._record(label, body)
        self._enrich(label, body)
        return self.respond(200, label.to_dict())

    def _record(self, label, body):
        if label.is_final():
            self.log.info("%s is final, leaving it as it is", label.label())
        if not label.carrier:
            raise BadRequest("carrier is required")
        self.log.debug("sync label %s, carrier=%s", label.label_id, label.carrier)
        self.store.save(label)
        return label

    def _enrich(self, label, body):
        for item in body.get("items", []):
            self.dispatch.track({"label_id": label.label_id, "item": item})
        slot = self.dispatch.cancel_slot({"label_id": label.label_id})
        if slot.get("error"):
            raise Conflict(slot["error"])
