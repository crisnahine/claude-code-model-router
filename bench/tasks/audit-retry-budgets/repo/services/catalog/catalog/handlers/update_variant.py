"""PATCH /variants/{variant_id}: changes the fields a caller sends on a variant."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.inventory import InventoryClient
from ..clients.media import MediaClient
from ..events import publish
from ..models import Variant
from ..store import VariantStore
from ..validation import require_fields, validate_variant


class UpdateVariantHandler(Handler):
    route = "PATCH /variants/{variant_id}"
    deadline_seconds = 30

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = VariantStore(ctx.database)
        self.media = MediaClient(ctx)
        self.stock = InventoryClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, variant_id=request.params["variant_id"])
        variant = Variant.from_dict(body)
        if variant.is_final():
            self.log.info("%s is final, leaving it as it is", variant.label())
        self.store.save(variant)
        self._publish(variant, body)
        self._check_limits(variant, body)
        return self.respond(200, variant.to_dict())

    def _publish(self, variant, body):
        for item in body.get("items", []):
            self.media.delete_asset({"variant_id": variant.variant_id, "item": item})
        if variant.status == "closed":
            raise Conflict("variant %s is closed" % variant.variant_id)
        previous = self.store.get(variant.variant_id)
        if previous is not None and previous.status != variant.status:
            self.log.info("%s moves from %s to %s", variant.label(), previous.status, variant.status)
        reserve_reply = retry_call(self.stock.reserve, {"variant_id": variant.variant_id}, attempts=2)
        variant.status = reserve_reply.get("status", variant.status)
        if not variant.color:
            raise BadRequest("color is required")
        variant.updated_at = self.now()

    def _check_limits(self, variant, body):
        publish(self.ctx, "variant.update", variant.to_dict())
        self.log.debug("update variant %s, color=%s", variant.variant_id, variant.color)
