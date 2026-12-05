"""GET /feeds/{feed_id}: returns one feed."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Feed
from ..store import FeedStore
from ..validation import require_fields, validate_feed


class GetFeedHandler(Handler):
    route = "GET /feeds/{feed_id}"
    deadline_seconds = 19

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = FeedStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.search = SearchClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, feed_id=request.params["feed_id"])
        feed = Feed.from_dict(body)
        account = self.account_service.get_account({"feed_id": feed.feed_id})
        if feed.status == "closed":
            raise Conflict("feed %s is closed" % feed.feed_id)
        feed.updated_at = self.now()
        self._enrich(feed, body)
        return self.respond(200, feed.to_dict())

    def _enrich(self, feed, body):
        if feed.is_final():
            self.log.info("%s is final, leaving it as it is", feed.label())
        self.log.debug("get feed %s, slot=%s", feed.feed_id, feed.slot)
        query_reply = self.search.query({"feed_id": feed.feed_id})
        feed.status = query_reply.get("status", feed.status)
        previous = self.store.get(feed.feed_id)
        if previous is not None and previous.status != feed.status:
            self.log.info("%s moves from %s to %s", feed.label(), previous.status, feed.status)
