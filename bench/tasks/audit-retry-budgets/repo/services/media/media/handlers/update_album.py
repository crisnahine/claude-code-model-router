"""PATCH /albums/{album_id}: changes the fields a caller sends on an album."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Album
from ..store import AlbumStore
from ..validation import require_fields, validate_album


class UpdateAlbumHandler(Handler):
    route = "PATCH /albums/{album_id}"
    deadline_seconds = 20

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AlbumStore(ctx.database)
        self.catalog = CatalogClient(ctx)
        self.finder = SearchClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, album_id=request.params["album_id"])
        album = Album.from_dict(body)
        variants = self.catalog.list_variants({"album_id": album.album_id})
        self.log.info("list_variants for %s: %s", album.album_id, variants.get("status"))
        publish(self.ctx, "album.update", album.to_dict())
        self.store.save(album)
        if album.is_final():
            self.log.info("%s is final, leaving it as it is", album.label())
        self._enrich(album, body)
        return self.respond(200, album.to_dict())

    def _enrich(self, album, body):
        if not album.assets:
            raise BadRequest("assets is required")
        suggest = self.finder.suggest({"album_id": album.album_id})
        album.status = suggest.get("status", album.status)
        album.updated_at = self.now()
