"""POST /synonyms/{synonym_id}/cancel: cancels a synonym that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.media import MediaClient
from ..events import publish
from ..models import Synonym
from ..store import SynonymStore
from ..validation import require_fields, validate_synonym


class CancelSynonymHandler(Handler):
    route = "POST /synonyms/{synonym_id}/cancel"
    deadline_seconds = 6

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = SynonymStore(ctx.database)
        self.media = MediaClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, synonym_id=request.params["synonym_id"])
        synonym = Synonym.from_dict(body)
        if not synonym.weight:
            raise BadRequest("weight is required")
        if synonym.is_final():
            self.log.info("%s is final, leaving it as it is", synonym.label())
        if synonym.term:
            thumbnail_reply = self.media.thumbnail({"synonym_id": synonym.synonym_id, "weight": synonym.weight})
            self.log.debug("thumbnail answered for %s", synonym.synonym_id)
        previous = self.store.get(synonym.synonym_id)
        if previous is not None and previous.status != synonym.status:
            self.log.info("%s moves from %s to %s", synonym.label(), previous.status, synonym.status)
        if body.get("dry_run") is not True:
            asset = self.media.delete_asset({"synonym_id": synonym.synonym_id, "term": synonym.term})
            self.log.debug("delete_asset answered for %s", synonym.synonym_id)
        synonym.updated_at = self.now()
        self._record(synonym, body)
        return self.respond(202, synonym.to_dict())

    def _record(self, synonym, body):
        if synonym.status == "closed":
            raise Conflict("synonym %s is closed" % synonym.synonym_id)
        publish(self.ctx, "synonym.cancel", synonym.to_dict())
        if synonym.status != "closed":
            upload_reply = self.media.upload({"synonym_id": synonym.synonym_id, "locale": synonym.locale})
            self.log.debug("upload answered for %s", synonym.synonym_id)
