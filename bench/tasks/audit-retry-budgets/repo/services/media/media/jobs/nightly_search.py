"""Runs each night: brings every open album in line with search."""
from service_base import Job

from ..clients.search import SearchClient
from ..models import Album


class NightlyAlbumIndexDocumentJob(Job):
    schedule = "10 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.finder = SearchClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            album = Album.from_dict(row)
            reply = self.finder.index_document({"album_id": album.album_id})
            if reply.get("status") == "failed":
                self.log.warning("index_document failed for %s", album.album_id)
                continue
            done += 1
        self.log.info("index_document: %d done", done)
        return done
