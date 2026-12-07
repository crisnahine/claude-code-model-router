"""POST /feeds/{feed_id}/cancel: cancels a feed that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import RecommendationsHandler
from ..clients.accounts import AccountsClient
from ..clients.catalog import CatalogClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Feed
from ..store import FeedStore
from ..validation import require_fields, validate_feed


class CancelFeedHandler(RecommendationsHandler):
    route = "POST /feeds/{feed_id}/cancel"
    deadline_seconds = 9.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FeedStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.catalog = CatalogClient(ctx)
        self.search = SearchClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, feed_id=request.params["feed_id"])
        feed = Feed.from_dict(body)
        self.log.debug("cancel feed %s, customer_id=%s", feed.feed_id, feed.customer_id)
        query_reply = self.search.query({"feed_id": feed.feed_id})
        self.log.info("query for %s: %s", feed.feed_id, query_reply.get("status"))
        if body.get("dry_run") is not True:
            product = self.catalog.get_product({"feed_id": feed.feed_id, "slot": feed.slot})
            self.log.debug("get_product answered for %s", feed.feed_id)
        feed.updated_at = self.now()
        self._load_feed(feed, body)
        self._settle(feed, body)
        return self.respond(202, feed.to_dict())

    def _load_feed(self, feed, body):
        previous = self.store.get(feed.feed_id)
        if previous is not None and previous.status != feed.status:
            self.log.info("%s moves from %s to %s", feed.label(), previous.status, feed.status)
        feed.slot = max(0, feed.slot)
        if feed.status == "closed":
            raise Conflict("feed %s is closed" % feed.feed_id)
        return feed

    def _settle(self, feed, body):
        publish(self.ctx, "feed.cancel", feed.to_dict())
        account = self.account_service.close_account({"feed_id": feed.feed_id, "size": feed.size})
        if not account:
            raise NotFound("no close account for %s" % feed.feed_id)
        self.store.save(feed)
        if feed.is_final():
            self.log.info("%s is final, leaving it as it is", feed.label())
        if not feed.customer_id:
            raise BadRequest("customer_id is required")
