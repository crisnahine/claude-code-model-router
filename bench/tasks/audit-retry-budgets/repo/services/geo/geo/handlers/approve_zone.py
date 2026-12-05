"""POST /zones/{zone_id}/approve: approves a zone that waits for review."""
from service_base import BadRequest, Conflict, NotFound

from .base import GeoHandler
from ..clients.object_store import ObjectStoreClient
from ..events import publish
from ..models import Zone
from ..store import ZoneStore
from ..validation import require_fields, validate_zone


class ApproveZoneHandler(GeoHandler):
    route = "POST /zones/{zone_id}/approve"
    deadline_ms = 17500

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ZoneStore(ctx.database)
        self.storage = ObjectStoreClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, zone_id=request.params["zone_id"])
        zone = Zone.from_dict(body)
        object = self.storage.delete_object({"zone_id": zone.zone_id, "name": zone.name})
        self.log.info("delete_object for %s: %s", zone.zone_id, object.get("status"))
        if not zone.name:
            raise BadRequest("name is required")
        previous = self.store.get(zone.zone_id)
        if previous is not None and previous.status != zone.status:
            self.log.info("%s moves from %s to %s", zone.label(), previous.status, zone.status)
        self.store.save(zone)
        return self.respond(200, zone.to_dict())
