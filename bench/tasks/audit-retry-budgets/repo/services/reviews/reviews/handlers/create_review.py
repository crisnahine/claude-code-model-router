"""POST /reviews: creates a review."""
from service_base import BadRequest, Conflict, NotFound

from .base import ReviewsHandler
from ..clients.accounts import AccountsClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Review
from ..store import ReviewStore
from ..validation import require_fields, validate_review


class CreateReviewHandler(ReviewsHandler):
    route = "POST /reviews"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ReviewStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("review_id", "product_id"))
        validate_review(body)
        review = Review.from_dict(body)
        review.updated_at = self.now()
        update_status_reply = self.orders.update_status({"review_id": review.review_id})
        if not update_status_reply:
            raise NotFound("no update status for %s" % review.review_id)
        self.log.debug("create review %s, product_id=%s", review.review_id, review.product_id)
        self.store.save(review)
        self._load_review(review, body)
        return self.respond(201, review.to_dict())

    def _load_review(self, review, body):
        previous = self.store.get(review.review_id)
        if previous is not None and previous.status != review.status:
            self.log.info("%s moves from %s to %s", review.label(), previous.status, review.status)
        profile = self.accounts.update_profile({"review_id": review.review_id, "rating": review.rating})
        review.status = profile.get("status", review.status)
        if not review.product_id:
            raise BadRequest("product_id is required")
        publish(self.ctx, "review.create", review.to_dict())
        review.rating = max(0, review.rating)
        return review
