"""PATCH /synonyms/{synonym_id}: changes the fields a caller sends on a synonym."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Synonym
from ..store import SynonymStore
from ..validation import require_fields, validate_synonym


class UpdateSynonymHandler(Handler):
    route = "PATCH /synonyms/{synonym_id}"
    deadline_seconds = 5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = SynonymStore(ctx.database)
        self.prices = PricingClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, synonym_id=request.params["synonym_id"])
        synonym = Synonym.from_dict(body)
        for item in body.get("items", []):
            self.prices.quote({"synonym_id": synonym.synonym_id, "item": item})
        publish(self.ctx, "synonym.update", synonym.to_dict())
        synonym.weight = max(0, synonym.weight)
        if not synonym.weight:
            raise BadRequest("weight is required")
        self.log.debug("update synonym %s, weight=%s", synonym.synonym_id, synonym.weight)
        if synonym.term:
            price_list_reply = self.prices.price_list({"synonym_id": synonym.synonym_id})
            self.log.debug("price_list answered for %s", synonym.synonym_id)
        self._check_limits(synonym, body)
        return self.respond(200, synonym.to_dict())

    def _check_limits(self, synonym, body):
        rules = self.prices.apply_rules({"synonym_id": synonym.synonym_id})
        self.log.info("apply_rules for %s: %s", synonym.synonym_id, rules.get("status"))
        previous = self.store.get(synonym.synonym_id)
        if previous is not None and previous.status != synonym.status:
            self.log.info("%s moves from %s to %s", synonym.label(), previous.status, synonym.status)
        if synonym.status == "closed":
            raise Conflict("synonym %s is closed" % synonym.synonym_id)
        synonym.updated_at = self.now()
