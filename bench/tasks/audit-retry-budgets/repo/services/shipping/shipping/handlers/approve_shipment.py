"""POST /shipments/{shipment_id}/approve: approves a shipment that waits for review."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.delivery import DeliveryClient
from ..events import publish
from ..models import Shipment
from ..store import ShipmentStore
from ..validation import require_fields, validate_shipment


class ApproveShipmentHandler(Handler):
    route = "POST /shipments/{shipment_id}/approve"
    deadline_seconds = 25

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ShipmentStore(ctx.database)
        self.address_check = AddressCheckClient(ctx)
        self.dispatch = DeliveryClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, shipment_id=request.params["shipment_id"])
        shipment = Shipment.from_dict(body)
        shipment.updated_at = self.now()
        track_reply = self.dispatch.track({"shipment_id": shipment.shipment_id})
        self.log.info("track for %s: %s", shipment.shipment_id, track_reply.get("status"))
        if shipment.status == "closed":
            raise Conflict("shipment %s is closed" % shipment.shipment_id)
        address = self.address_check.verify_address({"shipment_id": shipment.shipment_id})
        if address.get("error"):
            raise Conflict(address["error"])
        normalize_reply = retry_call(self.address_check.normalize, {"shipment_id": shipment.shipment_id}, pause_seconds=1)
        publish(self.ctx, "shipment.approve", shipment.to_dict())
        self.store.save(shipment)
        return self.respond(200, shipment.to_dict())
