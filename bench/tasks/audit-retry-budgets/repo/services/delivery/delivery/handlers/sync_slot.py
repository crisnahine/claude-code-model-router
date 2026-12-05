"""POST /slots/{slot_id}/sync: brings a slot in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.geo import GeoClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Slot
from ..store import SlotStore
from ..validation import require_fields, validate_slot


class SyncSlotHandler(Handler):
    route = "POST /slots/{slot_id}/sync"
    deadline_seconds = 10

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = SlotStore(ctx.database)
        self.geo = GeoClient(ctx)
        self.notifications = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, slot_id=request.params["slot_id"])
        slot = Slot.from_dict(body)
        if not slot.starts_at:
            raise BadRequest("starts_at is required")
        email = self.notifications.send_email({"slot_id": slot.slot_id, "starts_at": slot.starts_at})
        slot.status = email.get("status", slot.status)
        self.store.save(slot)
        publish(self.ctx, "slot.sync", slot.to_dict())
        geocode_reply = self.geo.geocode({"slot_id": slot.slot_id, "capacity": slot.capacity})
        self.log.info("geocode for %s: %s", slot.slot_id, geocode_reply.get("status"))
        self.log.debug("sync slot %s, starts_at=%s", slot.slot_id, slot.starts_at)
        return self.respond(200, slot.to_dict())
