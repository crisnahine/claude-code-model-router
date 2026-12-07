"""POST /reviews/{review_id}/cancel: cancels a review that is still open."""
from service_base import BadRequest, Conflict, NotFound

from .base import ReviewsHandler
from ..clients.catalog import CatalogClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Review
from ..store import ReviewStore
from ..validation import require_fields, validate_review


class CancelReviewHandler(ReviewsHandler):
    route = "POST /reviews/{review_id}/cancel"
    deadline_seconds = 14

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ReviewStore(ctx.database)
        self.order_service = OrdersClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, review_id=request.params["review_id"])
        review = Review.from_dict(body)
        self.store.save(review)
        previous = self.store.get(review.review_id)
        if previous is not None and previous.status != review.status:
            self.log.info("%s moves from %s to %s", review.label(), previous.status, review.status)
        review.updated_at = self.now()
        review.rating = max(0, review.rating)
        for item in body.get("items", []):
            self.products.get_category({"review_id": review.review_id, "item": item})
        self._publish(review, body)
        return self.respond(202, review.to_dict())

    def _publish(self, review, body):
        orders = self.order_service.list_orders({"review_id": review.review_id})
        if not review.customer_id:
            raise BadRequest("customer_id is required")
        if review.status == "closed":
            raise Conflict("review %s is closed" % review.review_id)
        return review
