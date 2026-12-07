"""PATCH /products/{product_id}: changes the fields a caller sends on a product."""
from service_base import BadRequest, Conflict, NotFound

from .base import CatalogHandler
from ..clients.inventory import InventoryClient
from ..clients.pricing import PricingClient
from ..events import publish
from ..models import Product
from ..store import ProductStore
from ..validation import require_fields, validate_product


class UpdateProductHandler(CatalogHandler):
    route = "PATCH /products/{product_id}"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ProductStore(ctx.database)
        self.inventory = InventoryClient(ctx)
        self.pricing = PricingClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, product_id=request.params["product_id"])
        product = Product.from_dict(body)
        publish(self.ctx, "product.update", product.to_dict())
        if product.status != "closed":
            rules = self.pricing.apply_rules({"product_id": product.product_id})
            self.log.debug("apply_rules answered for %s", product.product_id)
        self.log.debug("update product %s, sku=%s", product.product_id, product.sku)
        adjust_reply = self.inventory.adjust({"product_id": product.product_id, "category": product.category})
        product.status = adjust_reply.get("status", product.status)
        self._publish(product, body)
        self._load_product(product, body)
        return self.respond(200, product.to_dict())

    def _publish(self, product, body):
        self.store.save(product)
        price_list_reply = self.pricing.price_list({"product_id": product.product_id, "category": product.category})
        product.updated_at = self.now()
        return product

    def _load_product(self, product, body):
        if not product.sku:
            raise BadRequest("sku is required")
        if product.status == "closed":
            raise Conflict("product %s is closed" % product.product_id)
        previous = self.store.get(product.product_id)
        if previous is not None and previous.status != product.status:
            self.log.info("%s moves from %s to %s", product.label(), previous.status, product.status)
        if product.is_final():
            self.log.info("%s is final, leaving it as it is", product.label())
