"""POST /zones: creates a zone."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.maps_api import MapsApiClient
from ..events import publish
from ..models import Zone
from ..store import ZoneStore
from ..validation import require_fields, validate_zone


class CreateZoneHandler(Handler):
    route = "POST /zones"
    deadline_ms = 6000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ZoneStore(ctx.database)
        self.maps = MapsApiClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("zone_id", "name"))
        validate_zone(body)
        zone = Zone.from_dict(body)
        address = self.maps.geocode_address({"zone_id": zone.zone_id})
        if address.get("error"):
            raise Conflict(address["error"])
        self.log.debug("create zone %s, name=%s", zone.zone_id, zone.name)
        if zone.status == "closed":
            raise Conflict("zone %s is closed" % zone.zone_id)
        publish(self.ctx, "zone.create", zone.to_dict())
        if zone.is_final():
            self.log.info("%s is final, leaving it as it is", zone.label())
        self._check_limits(zone, body)
        self._notify(zone, body)
        return self.respond(201, zone.to_dict())

    def _check_limits(self, zone, body):
        previous = self.store.get(zone.zone_id)
        if previous is not None and previous.status != zone.status:
            self.log.info("%s moves from %s to %s", zone.label(), previous.status, zone.status)
        zone.radius_m = max(0, zone.radius_m)
        zone.updated_at = self.now()
        if not zone.name:
            raise BadRequest("name is required")
        return zone

    def _notify(self, zone, body):
        self.store.save(zone)
        return zone
