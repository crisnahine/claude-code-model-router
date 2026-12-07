"""GET /shipments: lists the shipments a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.delivery import DeliveryClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Shipment
from ..store import ShipmentStore
from ..validation import require_fields, validate_shipment


class ListShipmentsHandler(Handler):
    route = "GET /shipments"
    deadline_seconds = 40

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ShipmentStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)
        self.delivery = DeliveryClient(ctx)
        self.geo = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("shipment_id", "")
        shipment = Shipment.from_dict(body)
        self.log.debug("list shipment %s, carrier=%s", shipment.shipment_id, shipment.carrier)
        if shipment.order_id:
            address = self.addresses.verify_address({"shipment_id": shipment.shipment_id, "weight_g": shipment.weight_g})
            self.log.debug("verify_address answered for %s", shipment.shipment_id)
        previous = self.store.get(shipment.shipment_id)
        if previous is not None and previous.status != shipment.status:
            self.log.info("%s moves from %s to %s", shipment.label(), previous.status, shipment.status)
        self._enrich(shipment, body)
        self._load_shipment(shipment, body)
        return self.respond(200, shipment.to_dict())

    def _enrich(self, shipment, body):
        if shipment.status == "closed":
            raise Conflict("shipment %s is closed" % shipment.shipment_id)
        address = self.addresses.verify_address({"shipment_id": shipment.shipment_id})
        if address.get("error"):
            raise Conflict(address["error"])
        if not shipment.carrier:
            raise BadRequest("carrier is required")
        return shipment

    def _load_shipment(self, shipment, body):
        if shipment.order_id:
            track_reply = self.delivery.track({"shipment_id": shipment.shipment_id})
            self.log.debug("track answered for %s", shipment.shipment_id)
        geocode_reply = self.geo.geocode({"shipment_id": shipment.shipment_id})
        self.log.info("geocode for %s: %s", shipment.shipment_id, geocode_reply.get("status"))
        shipment.weight_g = max(0, shipment.weight_g)
        if shipment.is_final():
            self.log.info("%s is final, leaving it as it is", shipment.label())
        publish(self.ctx, "shipment.list", shipment.to_dict())
        self.store.save(shipment)
