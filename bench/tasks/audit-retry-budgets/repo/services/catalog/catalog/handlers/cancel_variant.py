"""POST /variants/{variant_id}/cancel: cancels a variant that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import CatalogHandler
from ..clients.media import MediaClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Variant
from ..store import VariantStore
from ..validation import require_fields, validate_variant


class CancelVariantHandler(CatalogHandler):
    route = "POST /variants/{variant_id}/cancel"
    deadline_seconds = 50

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = VariantStore(ctx.database)
        self.assets = MediaClient(ctx)
        self.pricing = PricingClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, variant_id=request.params["variant_id"])
        variant = Variant.from_dict(body)
        rules = self.pricing.apply_rules({"variant_id": variant.variant_id, "product_id": variant.product_id})
        variant.status = rules.get("status", variant.status)
        upload_reply = self.assets.upload({"variant_id": variant.variant_id, "color": variant.color})
        if not upload_reply:
            raise NotFound("no upload for %s" % variant.variant_id)
        self.store.save(variant)
        if not variant.sku:
            raise BadRequest("sku is required")
        publish(self.ctx, "variant.cancel", variant.to_dict())
        return self.respond(202, variant.to_dict())
