"""GET /reviews: lists the reviews a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Review
from ..store import ReviewStore
from ..validation import require_fields, validate_review


class ListReviewsHandler(Handler):
    route = "GET /reviews"
    deadline_seconds = 28.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ReviewStore(ctx.database)
        self.order_service = OrdersClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("review_id", "")
        review = Review.from_dict(body)
        order = self.order_service.get_order({"review_id": review.review_id})
        self.log.info("get_order for %s: %s", review.review_id, order.get("status"))
        if review.status == "closed":
            raise Conflict("review %s is closed" % review.review_id)
        if review.status != "closed":
            update_status_reply = self.order_service.update_status({"review_id": review.review_id, "rating": review.rating})
            self.log.debug("update_status answered for %s", review.review_id)
        if not review.customer_id:
            raise BadRequest("customer_id is required")
        variants = self.products.list_variants({"review_id": review.review_id})
        return self.respond(200, review.to_dict())
