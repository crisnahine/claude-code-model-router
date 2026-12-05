"""POST /variants: creates a variant."""
from service_base import BadRequest, Conflict, NotFound

from .base import CatalogHandler
from ..clients.inventory import InventoryClient
from ..clients.media import MediaClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Variant
from ..store import VariantStore
from ..validation import require_fields, validate_variant


class CreateVariantHandler(CatalogHandler):
    route = "POST /variants"
    deadline_seconds = 60

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = VariantStore(ctx.database)
        self.assets = MediaClient(ctx)
        self.inventory = InventoryClient(ctx)
        self.pricing = PricingClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("variant_id", "product_id"))
        validate_variant(body)
        variant = Variant.from_dict(body)
        publish(self.ctx, "variant.create", variant.to_dict())
        self.log.debug("create variant %s, sku=%s", variant.variant_id, variant.sku)
        upload_reply = self.assets.upload({"variant_id": variant.variant_id, "color": variant.color})
        self.log.info("upload for %s: %s", variant.variant_id, upload_reply.get("status"))
        if variant.status == "closed":
            raise Conflict("variant %s is closed" % variant.variant_id)
        variant.updated_at = self.now()
        self._publish(variant, body)
        self._settle(variant, body)
        return self.respond(201, variant.to_dict())

    def _publish(self, variant, body):
        self.store.save(variant)
        if variant.is_final():
            self.log.info("%s is final, leaving it as it is", variant.label())
        for item in body.get("items", []):
            self.inventory.release({"variant_id": variant.variant_id, "item": item})
        return variant

    def _settle(self, variant, body):
        previous = self.store.get(variant.variant_id)
        if previous is not None and previous.status != variant.status:
            self.log.info("%s moves from %s to %s", variant.label(), previous.status, variant.status)
        if not variant.sku:
            raise BadRequest("sku is required")
        quote_reply = self.pricing.quote({"variant_id": variant.variant_id})
        if not quote_reply:
            raise NotFound("no quote for %s" % variant.variant_id)
        return variant
