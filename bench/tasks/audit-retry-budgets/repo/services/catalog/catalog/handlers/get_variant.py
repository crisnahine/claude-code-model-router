"""GET /variants/{variant_id}: returns one variant."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import CatalogHandler
from ..clients.media import MediaClient
from ..clients.pricing import PricingClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Variant
from ..store import VariantStore
from ..validation import require_fields, validate_variant


class GetVariantHandler(CatalogHandler):
    route = "GET /variants/{variant_id}"
    deadline_seconds = 26

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = VariantStore(ctx.database)
        self.media = MediaClient(ctx)
        self.pricing = PricingClient(ctx)
        self.search = SearchClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, variant_id=request.params["variant_id"])
        variant = Variant.from_dict(body)
        query_reply = retry_call(self.search.query, {"variant_id": variant.variant_id, "sku": variant.sku})
        if not query_reply:
            raise NotFound("no query for %s" % variant.variant_id)
        previous = self.store.get(variant.variant_id)
        if previous is not None and previous.status != variant.status:
            self.log.info("%s moves from %s to %s", variant.label(), previous.status, variant.status)
        if body.get("dry_run") is not True:
            thumbnail_reply = self.media.thumbnail({"variant_id": variant.variant_id, "color": variant.color})
            self.log.debug("thumbnail answered for %s", variant.variant_id)
        if not variant.sku:
            raise BadRequest("sku is required")
        self._publish(variant, body)
        self._refresh_variant(variant, body)
        return self.respond(200, variant.to_dict())

    def _publish(self, variant, body):
        self.log.debug("get variant %s, sku=%s", variant.variant_id, variant.sku)
        if variant.status == "closed":
            raise Conflict("variant %s is closed" % variant.variant_id)
        return variant

    def _refresh_variant(self, variant, body):
        if variant.product_id:
            quote_reply = self.pricing.quote({"variant_id": variant.variant_id})
            self.log.debug("quote answered for %s", variant.variant_id)
        if variant.is_final():
            self.log.info("%s is final, leaving it as it is", variant.label())
        self.store.save(variant)
        query_reply = self.search.query({"variant_id": variant.variant_id, "product_id": variant.product_id})
        self.log.info("query for %s: %s", variant.variant_id, query_reply.get("status"))
        variant.updated_at = self.now()
        return variant
