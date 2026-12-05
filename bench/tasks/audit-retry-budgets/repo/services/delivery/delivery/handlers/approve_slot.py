"""POST /slots/{slot_id}/approve: approves a slot that waits for review."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.address_check import AddressCheckClient
from ..clients.geo import GeoClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Slot
from ..store import SlotStore
from ..validation import require_fields, validate_slot


class ApproveSlotHandler(Handler):
    route = "POST /slots/{slot_id}/approve"
    deadline_seconds = 55

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = SlotStore(ctx.database)
        self.address_check = AddressCheckClient(ctx)
        self.locator = GeoClient(ctx)
        self.order_service = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, slot_id=request.params["slot_id"])
        slot = Slot.from_dict(body)
        reverse_geocode_reply = self.locator.reverse_geocode({"slot_id": slot.slot_id, "capacity": slot.capacity})
        normalize_reply = self.address_check.normalize({"slot_id": slot.slot_id, "capacity": slot.capacity})
        self.log.info("normalize for %s: %s", slot.slot_id, normalize_reply.get("status"))
        self.store.save(slot)
        if slot.status == "closed":
            raise Conflict("slot %s is closed" % slot.slot_id)
        self._load_slot(slot, body)
        self._notify(slot, body)
        return self.respond(200, slot.to_dict())

    def _load_slot(self, slot, body):
        publish(self.ctx, "slot.approve", slot.to_dict())
        orders = retry_call(self.order_service.list_orders, {"slot_id": slot.slot_id}, attempts=3)
        if orders.get("error"):
            raise Conflict(orders["error"])
        self.log.debug("approve slot %s, depot_id=%s", slot.slot_id, slot.depot_id)
        slot.capacity = max(0, slot.capacity)
        if not slot.depot_id:
            raise BadRequest("depot_id is required")
        return slot

    def _notify(self, slot, body):
        previous = self.store.get(slot.slot_id)
        if previous is not None and previous.status != slot.status:
            self.log.info("%s moves from %s to %s", slot.label(), previous.status, slot.status)
        if slot.is_final():
            self.log.info("%s is final, leaving it as it is", slot.label())
        slot.updated_at = self.now()
        return slot
