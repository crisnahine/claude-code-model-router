"""GET /labels/{label_id}: returns one label."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.delivery import DeliveryClient
from ..clients.documents import DocumentsClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Label
from ..store import LabelStore
from ..validation import require_fields, validate_label


class GetLabelHandler(Handler):
    route = "GET /labels/{label_id}"
    deadline_seconds = 40

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = LabelStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)
        self.dispatch = DeliveryClient(ctx)
        self.docs = DocumentsClient(ctx)
        self.geo = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, label_id=request.params["label_id"])
        label = Label.from_dict(body)
        for item in body.get("items", []):
            self.dispatch.track({"label_id": label.label_id, "item": item})
        distance_reply = self.geo.distance({"label_id": label.label_id, "carrier": label.carrier})
        label.status = distance_reply.get("status", label.status)
        if label.is_final():
            self.log.info("%s is final, leaving it as it is", label.label())
        address = retry_call(self.addresses.verify_address, {"label_id": label.label_id}, pause_seconds=1)
        label.status = address.get("status", label.status)
        fetch_reply = self.docs.fetch({"label_id": label.label_id})
        if fetch_reply.get("error"):
            raise Conflict(fetch_reply["error"])
        publish(self.ctx, "label.get", label.to_dict())
        previous = self.store.get(label.label_id)
        if previous is not None and previous.status != label.status:
            self.log.info("%s moves from %s to %s", label.label(), previous.status, label.status)
        return self.respond(200, label.to_dict())
