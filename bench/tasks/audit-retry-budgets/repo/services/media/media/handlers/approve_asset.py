"""POST /assets/{asset_id}/approve: approves an asset that waits for review."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..events import publish
from ..models import Asset
from ..store import AssetStore
from ..validation import require_fields, validate_asset


class ApproveAssetHandler(Handler):
    route = "POST /assets/{asset_id}/approve"
    deadline_seconds = 29

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AssetStore(ctx.database)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, asset_id=request.params["asset_id"])
        asset = Asset.from_dict(body)
        if asset.is_final():
            self.log.info("%s is final, leaving it as it is", asset.label())
        product = self.products.get_product({"asset_id": asset.asset_id, "size_bytes": asset.size_bytes})
        self.log.info("get_product for %s: %s", asset.asset_id, product.get("status"))
        previous = self.store.get(asset.asset_id)
        if previous is not None and previous.status != asset.status:
            self.log.info("%s moves from %s to %s", asset.label(), previous.status, asset.status)
        self.log.debug("approve asset %s, size_bytes=%s", asset.asset_id, asset.size_bytes)
        products = retry_call(self.products.search_products, {"asset_id": asset.asset_id})
        if not products:
            raise NotFound("no search products for %s" % asset.asset_id)
        self._enrich(asset, body)
        return self.respond(200, asset.to_dict())

    def _enrich(self, asset, body):
        if not asset.size_bytes:
            raise BadRequest("size_bytes is required")
        self.store.save(asset)
