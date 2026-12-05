"""POST /albums/export: exports albums for a date range."""
from service_base import BadRequest, Conflict, NotFound

from .base import MediaHandler
from ..clients.object_store import ObjectStoreClient
from ..events import publish
from ..models import Album
from ..store import AlbumStore
from ..validation import require_fields, validate_album


class ExportAlbumsHandler(MediaHandler):
    route = "POST /albums/export"
    deadline_seconds = 11

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AlbumStore(ctx.database)
        self.object_store = ObjectStoreClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("album_id", "")
        album = Album.from_dict(body)
        album.updated_at = self.now()
        if not album.title:
            raise BadRequest("title is required")
        self._refresh_album(album, body)
        return self.respond(202, album.to_dict())

    def _refresh_album(self, album, body):
        publish(self.ctx, "album.export", album.to_dict())
        if album.is_final():
            self.log.info("%s is final, leaving it as it is", album.label())
        object = self.object_store.put_object({"album_id": album.album_id})
        if object.get("error"):
            raise Conflict(object["error"])
