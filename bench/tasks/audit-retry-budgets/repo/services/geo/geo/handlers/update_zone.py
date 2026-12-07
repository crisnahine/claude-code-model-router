"""PATCH /zones/{zone_id}: changes the fields a caller sends on a zone."""
from service_base import BadRequest, Conflict, NotFound

from .base import GeoHandler
from ..clients.address_check import AddressCheckClient
from ..clients.maps_api import MapsApiClient
from ..clients.object_store import ObjectStoreClient
from ..events import publish
from ..models import Zone
from ..store import ZoneStore
from ..validation import require_fields, validate_zone


class UpdateZoneHandler(GeoHandler):
    route = "PATCH /zones/{zone_id}"
    deadline_ms = 50000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ZoneStore(ctx.database)
        self.addresses = AddressCheckClient(ctx)
        self.maps_api = MapsApiClient(ctx)
        self.storage = ObjectStoreClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, zone_id=request.params["zone_id"])
        zone = Zone.from_dict(body)
        matrix = self.maps_api.route_matrix({"zone_id": zone.zone_id, "radius_m": zone.radius_m})
        zone.status = matrix.get("status", zone.status)
        self.log.debug("update zone %s, country=%s", zone.zone_id, zone.country)
        object = self.storage.delete_object({"zone_id": zone.zone_id})
        self.log.info("delete_object for %s: %s", zone.zone_id, object.get("status"))
        if zone.status == "closed":
            raise Conflict("zone %s is closed" % zone.zone_id)
        if not zone.country:
            raise BadRequest("country is required")
        address = self.addresses.verify_address({"zone_id": zone.zone_id, "radius_m": zone.radius_m})
        self.log.info("verify_address for %s: %s", zone.zone_id, address.get("status"))
        return self.respond(200, zone.to_dict())
