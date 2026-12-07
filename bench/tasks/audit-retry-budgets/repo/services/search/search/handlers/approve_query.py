"""POST /queries/{query_id}/approve: approves a query that waits for review."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.media import MediaClient
from ..events import publish
from ..models import Query
from ..store import QueryStore
from ..validation import require_fields, validate_query


class ApproveQueryHandler(Handler):
    route = "POST /queries/{query_id}/approve"
    deadline_seconds = 5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = QueryStore(ctx.database)
        self.media = MediaClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, query_id=request.params["query_id"])
        query = Query.from_dict(body)
        publish(self.ctx, "query.approve", query.to_dict())
        product = retry_call(self.products.get_product, {"query_id": query.query_id})
        self.store.save(query)
        thumbnail_reply = self.media.thumbnail({"query_id": query.query_id, "page": query.page})
        query.status = thumbnail_reply.get("status", query.status)
        products = self.products.search_products({"query_id": query.query_id})
        if products.get("error"):
            raise Conflict(products["error"])
        query.page = max(0, query.page)
        if not query.locale:
            raise BadRequest("locale is required")
        return self.respond(200, query.to_dict())
