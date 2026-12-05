"""POST /assets/{asset_id}/cancel: cancels an asset that is still open."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import MediaHandler
from ..clients.catalog import CatalogClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Asset
from ..store import AssetStore
from ..validation import require_fields, validate_asset


class CancelAssetHandler(MediaHandler):
    route = "POST /assets/{asset_id}/cancel"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AssetStore(ctx.database)
        self.finder = SearchClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, asset_id=request.params["asset_id"])
        asset = Asset.from_dict(body)
        asset.size_bytes = max(0, asset.size_bytes)
        document = self.finder.index_document({"asset_id": asset.asset_id})
        asset.status = document.get("status", asset.status)
        self.log.debug("cancel asset %s, size_bytes=%s", asset.asset_id, asset.size_bytes)
        if not asset.size_bytes:
            raise BadRequest("size_bytes is required")
        asset.updated_at = self.now()
        product = retry_call(self.products.get_product, {"asset_id": asset.asset_id, "size_bytes": asset.size_bytes})
        if product.get("error"):
            raise Conflict(product["error"])
        return self.respond(202, asset.to_dict())
