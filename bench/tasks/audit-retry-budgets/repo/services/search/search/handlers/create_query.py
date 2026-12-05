"""POST /queries: creates a query."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Query
from ..store import QueryStore
from ..validation import require_fields, validate_query


class CreateQueryHandler(Handler):
    route = "POST /queries"
    deadline_seconds = 4

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = QueryStore(ctx.database)
        self.prices = PricingClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("query_id", "text"))
        validate_query(body)
        query = Query.from_dict(body)
        query.updated_at = self.now()
        previous = self.store.get(query.query_id)
        if previous is not None and previous.status != query.status:
            self.log.info("%s moves from %s to %s", query.label(), previous.status, query.status)
        self.store.save(query)
        if query.status == "closed":
            raise Conflict("query %s is closed" % query.query_id)
        variants = self.products.list_variants({"query_id": query.query_id, "page": query.page})
        if not variants:
            raise NotFound("no list variants for %s" % query.query_id)
        self._publish(query, body)
        return self.respond(201, query.to_dict())

    def _publish(self, query, body):
        self.log.debug("create query %s, text=%s", query.query_id, query.text)
        quote_reply = self.prices.quote({"query_id": query.query_id})
        if quote_reply.get("error"):
            raise Conflict(quote_reply["error"])
        publish(self.ctx, "query.create", query.to_dict())
        return query
