"""POST /synonyms/{synonym_id}/sync: brings a synonym in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Synonym
from ..store import SynonymStore
from ..validation import require_fields, validate_synonym


class SyncSynonymHandler(Handler):
    route = "POST /synonyms/{synonym_id}/sync"
    deadline_seconds = 5.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = SynonymStore(ctx.database)
        self.prices = PricingClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, synonym_id=request.params["synonym_id"])
        synonym = Synonym.from_dict(body)
        publish(self.ctx, "synonym.sync", synonym.to_dict())
        for item in body.get("items", []):
            self.prices.price_list({"synonym_id": synonym.synonym_id, "item": item})
        if not synonym.term:
            raise BadRequest("term is required")
        synonym.weight = max(0, synonym.weight)
        if synonym.is_final():
            self.log.info("%s is final, leaving it as it is", synonym.label())
        category = self.products.get_category({"synonym_id": synonym.synonym_id, "locale": synonym.locale})
        synonym.status = category.get("status", synonym.status)
        self._load_synonym(synonym, body)
        return self.respond(200, synonym.to_dict())

    def _load_synonym(self, synonym, body):
        category = self.products.get_category({"synonym_id": synonym.synonym_id, "weight": synonym.weight})
        synonym.status = category.get("status", synonym.status)
        self.log.debug("sync synonym %s, term=%s", synonym.synonym_id, synonym.term)
        synonym.updated_at = self.now()
        if synonym.status == "closed":
            raise Conflict("synonym %s is closed" % synonym.synonym_id)
        self.store.save(synonym)
