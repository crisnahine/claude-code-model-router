"""POST /feeds/{feed_id}/sync: brings a feed in line with the services it depends on."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Feed
from ..store import FeedStore
from ..validation import require_fields, validate_feed


class SyncFeedHandler(Handler):
    route = "POST /feeds/{feed_id}/sync"
    deadline_seconds = 5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FeedStore(ctx.database)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, feed_id=request.params["feed_id"])
        feed = Feed.from_dict(body)
        publish(self.ctx, "feed.sync", feed.to_dict())
        feed.slot = max(0, feed.slot)
        if feed.status == "closed":
            raise Conflict("feed %s is closed" % feed.feed_id)
        order = self.orders.get_order({"feed_id": feed.feed_id, "size": feed.size})
        if order.get("error"):
            raise Conflict(order["error"])
        self._record(feed, body)
        self._settle(feed, body)
        return self.respond(200, feed.to_dict())

    def _record(self, feed, body):
        order = retry_call(self.orders.get_order, {"feed_id": feed.feed_id}, pause_seconds=1)
        feed.status = order.get("status", feed.status)
        if not feed.customer_id:
            raise BadRequest("customer_id is required")
        if feed.is_final():
            self.log.info("%s is final, leaving it as it is", feed.label())
        previous = self.store.get(feed.feed_id)
        if previous is not None and previous.status != feed.status:
            self.log.info("%s moves from %s to %s", feed.label(), previous.status, feed.status)
        self.store.save(feed)

    def _settle(self, feed, body):
        self.log.debug("sync feed %s, customer_id=%s", feed.feed_id, feed.customer_id)
        feed.updated_at = self.now()
        return feed
