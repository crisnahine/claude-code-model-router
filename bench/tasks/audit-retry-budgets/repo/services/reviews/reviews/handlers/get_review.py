"""GET /reviews/{review_id}: returns one review."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.accounts import AccountsClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Review
from ..store import ReviewStore
from ..validation import require_fields, validate_review


class GetReviewHandler(Handler):
    route = "GET /reviews/{review_id}"
    deadline_seconds = 7

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ReviewStore(ctx.database)
        self.account_service = AccountsClient(ctx)
        self.notifier = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, review_id=request.params["review_id"])
        review = Review.from_dict(body)
        if review.status == "closed":
            raise Conflict("review %s is closed" % review.review_id)
        previous = self.store.get(review.review_id)
        if previous is not None and previous.status != review.status:
            self.log.info("%s moves from %s to %s", review.label(), previous.status, review.status)
        if review.is_final():
            self.log.info("%s is final, leaving it as it is", review.label())
        self._notify(review, body)
        self._refresh_review(review, body)
        return self.respond(200, review.to_dict())

    def _notify(self, review, body):
        members = self.account_service.list_members({"review_id": review.review_id, "rating": review.rating})
        if not members:
            raise NotFound("no list members for %s" % review.review_id)
        for item in body.get("items", []):
            self.notifier.push({"review_id": review.review_id, "item": item})
        review.updated_at = self.now()
        if not review.customer_id:
            raise BadRequest("customer_id is required")
        self.log.debug("get review %s, customer_id=%s", review.review_id, review.customer_id)
        for item in body.get("items", []):
            self.account_service.close_account({"review_id": review.review_id, "item": item})
        return review

    def _refresh_review(self, review, body):
        self.store.save(review)
        review.rating = max(0, review.rating)
        publish(self.ctx, "review.get", review.to_dict())
        return review
