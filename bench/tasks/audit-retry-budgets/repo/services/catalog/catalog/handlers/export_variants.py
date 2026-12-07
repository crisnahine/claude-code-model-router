"""POST /variants/export: exports variants for a date range."""
from service_base import BadRequest, Conflict, NotFound

from .base import CatalogHandler
from ..clients.media import MediaClient
from ..events import publish
from ..models import Variant
from ..store import VariantStore
from ..validation import require_fields, validate_variant


class ExportVariantsHandler(CatalogHandler):
    route = "POST /variants/export"
    deadline_seconds = 1

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = VariantStore(ctx.database)
        self.assets = MediaClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("variant_id", "")
        variant = Variant.from_dict(body)
        previous = self.store.get(variant.variant_id)
        if previous is not None and previous.status != variant.status:
            self.log.info("%s moves from %s to %s", variant.label(), previous.status, variant.status)
        if variant.status == "closed":
            raise Conflict("variant %s is closed" % variant.variant_id)
        if not variant.color:
            raise BadRequest("color is required")
        for item in body.get("items", []):
            self.assets.delete_asset({"variant_id": variant.variant_id, "item": item})
        self.store.save(variant)
        self._load_variant(variant, body)
        return self.respond(202, variant.to_dict())

    def _load_variant(self, variant, body):
        if variant.is_final():
            self.log.info("%s is final, leaving it as it is", variant.label())
        self.log.debug("export variant %s, color=%s", variant.variant_id, variant.color)
        variant.updated_at = self.now()
        publish(self.ctx, "variant.export", variant.to_dict())
        if body.get("dry_run") is not True:
            thumbnail_reply = self.assets.thumbnail({"variant_id": variant.variant_id, "product_id": variant.product_id})
            self.log.debug("thumbnail answered for %s", variant.variant_id)
        return variant
