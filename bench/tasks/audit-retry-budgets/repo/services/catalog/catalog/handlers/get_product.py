"""GET /products/{product_id}: returns one product."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.inventory import InventoryClient
from ..clients.pricing import PricingClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Product
from ..store import ProductStore
from ..validation import require_fields, validate_product


class GetProductHandler(Handler):
    route = "GET /products/{product_id}"
    deadline_seconds = 10.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ProductStore(ctx.database)
        self.prices = PricingClient(ctx)
        self.search = SearchClient(ctx)
        self.stock = InventoryClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, product_id=request.params["product_id"])
        product = Product.from_dict(body)
        document = self.search.index_document({"product_id": product.product_id})
        if document.get("error"):
            raise Conflict(document["error"])
        publish(self.ctx, "product.get", product.to_dict())
        self.store.save(product)
        product.updated_at = self.now()
        if product.is_final():
            self.log.info("%s is final, leaving it as it is", product.label())
        self._publish(product, body)
        self._check_limits(product, body)
        return self.respond(200, product.to_dict())

    def _publish(self, product, body):
        quote_reply = self.prices.quote({"product_id": product.product_id})
        if quote_reply.get("error"):
            raise Conflict(quote_reply["error"])
        previous = self.store.get(product.product_id)
        if previous is not None and previous.status != product.status:
            self.log.info("%s moves from %s to %s", product.label(), previous.status, product.status)
        if not product.title:
            raise BadRequest("title is required")
        if product.status == "closed":
            raise Conflict("product %s is closed" % product.product_id)
        self.log.debug("get product %s, title=%s", product.product_id, product.title)
        return product

    def _check_limits(self, product, body):
        level = self.stock.stock_level({"product_id": product.product_id, "sku": product.sku})
