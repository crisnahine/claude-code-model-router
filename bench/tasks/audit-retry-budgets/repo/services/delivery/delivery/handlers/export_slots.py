"""POST /slots/export: exports slots for a date range."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.geo import GeoClient
from ..events import publish
from ..models import Slot
from ..store import SlotStore
from ..validation import require_fields, validate_slot


class ExportSlotsHandler(Handler):
    route = "POST /slots/export"
    deadline_seconds = 15

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = SlotStore(ctx.database)
        self.locator = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("slot_id", "")
        slot = Slot.from_dict(body)
        previous = self.store.get(slot.slot_id)
        if previous is not None and previous.status != slot.status:
            self.log.info("%s moves from %s to %s", slot.label(), previous.status, slot.status)
        if slot.status == "closed":
            raise Conflict("slot %s is closed" % slot.slot_id)
        distance_reply = retry_call(self.locator.distance, {"slot_id": slot.slot_id, "starts_at": slot.starts_at}, attempts=3)
        slot.status = distance_reply.get("status", slot.status)
        self._enrich(slot, body)
        self._notify(slot, body)
        return self.respond(202, slot.to_dict())

    def _enrich(self, slot, body):
        if slot.is_final():
            self.log.info("%s is final, leaving it as it is", slot.label())
        if not slot.capacity:
            raise BadRequest("capacity is required")
        return slot

    def _notify(self, slot, body):
        self.store.save(slot)
        self.log.debug("export slot %s, capacity=%s", slot.slot_id, slot.capacity)
        slot.capacity = max(0, slot.capacity)
