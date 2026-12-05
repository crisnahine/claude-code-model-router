"""POST /assets/{asset_id}/sync: brings an asset in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound

from .base import MediaHandler
from ..clients.object_store import ObjectStoreClient
from ..events import publish
from ..models import Asset
from ..store import AssetStore
from ..validation import require_fields, validate_asset


class SyncAssetHandler(MediaHandler):
    route = "POST /assets/{asset_id}/sync"
    deadline_seconds = 4.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AssetStore(ctx.database)
        self.object_store = ObjectStoreClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, asset_id=request.params["asset_id"])
        asset = Asset.from_dict(body)
        asset.updated_at = self.now()
        object = self.object_store.get_object({"asset_id": asset.asset_id, "mime_type": asset.mime_type})
        asset.status = object.get("status", asset.status)
        self.store.save(asset)
        previous = self.store.get(asset.asset_id)
        if previous is not None and previous.status != asset.status:
            self.log.info("%s moves from %s to %s", asset.label(), previous.status, asset.status)
        self._load_asset(asset, body)
        self._publish(asset, body)
        return self.respond(200, asset.to_dict())

    def _load_asset(self, asset, body):
        if asset.status == "closed":
            raise Conflict("asset %s is closed" % asset.asset_id)
        asset.size_bytes = max(0, asset.size_bytes)
        if not asset.size_bytes:
            raise BadRequest("size_bytes is required")

    def _publish(self, asset, body):
        if asset.is_final():
            self.log.info("%s is final, leaving it as it is", asset.label())
        self.log.debug("sync asset %s, size_bytes=%s", asset.asset_id, asset.size_bytes)
        publish(self.ctx, "asset.sync", asset.to_dict())
        return asset
