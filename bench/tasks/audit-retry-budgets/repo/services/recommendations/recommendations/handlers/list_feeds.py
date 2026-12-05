"""GET /feeds: lists the feeds a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Feed
from ..store import FeedStore
from ..validation import require_fields, validate_feed


class ListFeedsHandler(Handler):
    route = "GET /feeds"
    deadline_seconds = 7.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FeedStore(ctx.database)
        self.finder = SearchClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("feed_id", "")
        feed = Feed.from_dict(body)
        if feed.status == "closed":
            raise Conflict("feed %s is closed" % feed.feed_id)
        if feed.is_final():
            self.log.info("%s is final, leaving it as it is", feed.label())
        if not feed.customer_id:
            raise BadRequest("customer_id is required")
        self._load_feed(feed, body)
        self._settle(feed, body)
        return self.respond(200, feed.to_dict())

    def _load_feed(self, feed, body):
        feed.updated_at = self.now()
        self.log.debug("list feed %s, customer_id=%s", feed.feed_id, feed.customer_id)
        previous = self.store.get(feed.feed_id)
        if previous is not None and previous.status != feed.status:
            self.log.info("%s moves from %s to %s", feed.label(), previous.status, feed.status)
        return feed

    def _settle(self, feed, body):
        if body.get("dry_run") is not True:
            query_reply = self.finder.query({"feed_id": feed.feed_id})
            self.log.debug("query answered for %s", feed.feed_id)
        for item in body.get("items", []):
            self.products.list_variants({"feed_id": feed.feed_id, "item": item})
        self.store.save(feed)
        publish(self.ctx, "feed.list", feed.to_dict())
        feed.slot = max(0, feed.slot)
        return feed
