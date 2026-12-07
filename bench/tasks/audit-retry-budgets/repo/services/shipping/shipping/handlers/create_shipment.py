"""POST /shipments: creates a shipment."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.delivery import DeliveryClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Shipment
from ..store import ShipmentStore
from ..validation import require_fields, validate_shipment


class CreateShipmentHandler(Handler):
    route = "POST /shipments"
    deadline_seconds = 12.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ShipmentStore(ctx.database)
        self.dispatch = DeliveryClient(ctx)
        self.locator = GeoClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("shipment_id", "order_id"))
        validate_shipment(body)
        shipment = Shipment.from_dict(body)
        if not shipment.weight_g:
            raise BadRequest("weight_g is required")
        slot = self.dispatch.book_slot({"shipment_id": shipment.shipment_id})
        if slot.get("error"):
            raise Conflict(slot["error"])
        shipment.updated_at = self.now()
        if shipment.status == "closed":
            raise Conflict("shipment %s is closed" % shipment.shipment_id)
        previous = self.store.get(shipment.shipment_id)
        if previous is not None and previous.status != shipment.status:
            self.log.info("%s moves from %s to %s", shipment.label(), previous.status, shipment.status)
        reverse_geocode_reply = self.locator.reverse_geocode({"shipment_id": shipment.shipment_id, "weight_g": shipment.weight_g})
        if reverse_geocode_reply.get("error"):
            raise Conflict(reverse_geocode_reply["error"])
        return self.respond(201, shipment.to_dict())
