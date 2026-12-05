"""POST /queries/{query_id}/cancel: cancels a query that is still open."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Query
from ..store import QueryStore
from ..validation import require_fields, validate_query


class CancelQueryHandler(Handler):
    route = "POST /queries/{query_id}/cancel"
    deadline_seconds = 6.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = QueryStore(ctx.database)
        self.pricing = PricingClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, query_id=request.params["query_id"])
        query = Query.from_dict(body)
        quote_reply = self.pricing.quote({"query_id": query.query_id})
        self.log.info("quote for %s: %s", query.query_id, quote_reply.get("status"))
        query.page = max(0, query.page)
        if query.is_final():
            self.log.info("%s is final, leaving it as it is", query.label())
        publish(self.ctx, "query.cancel", query.to_dict())
        previous = self.store.get(query.query_id)
        if previous is not None and previous.status != query.status:
            self.log.info("%s moves from %s to %s", query.label(), previous.status, query.status)
        self._publish(query, body)
        self._load_query(query, body)
        return self.respond(202, query.to_dict())

    def _publish(self, query, body):
        query.updated_at = self.now()
        self.log.debug("cancel query %s, text=%s", query.query_id, query.text)
        if not query.text:
            raise BadRequest("text is required")
        self.store.save(query)

    def _load_query(self, query, body):
        if query.status == "closed":
            raise Conflict("query %s is closed" % query.query_id)
        product = self.products.get_product({"query_id": query.query_id})
        if not product:
            raise NotFound("no get product for %s" % query.query_id)
        return query
