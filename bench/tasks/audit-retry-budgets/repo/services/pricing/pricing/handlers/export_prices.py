"""POST /prices/export: exports prices for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..events import publish
from ..models import Price
from ..store import PriceStore
from ..validation import require_fields, validate_price


class ExportPricesHandler(Handler):
    route = "POST /prices/export"
    deadline_seconds = 7.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PriceStore(ctx.database)
        self.catalog = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("price_id", "")
        price = Price.from_dict(body)
        previous = self.store.get(price.price_id)
        if previous is not None and previous.status != price.status:
            self.log.info("%s moves from %s to %s", price.label(), previous.status, price.status)
        self.store.save(price)
        product = self.catalog.get_product({"price_id": price.price_id})
        if not product:
            raise NotFound("no get product for %s" % price.price_id)
        price.amount_cents = max(0, price.amount_cents)
        publish(self.ctx, "price.export", price.to_dict())
        self._check_limits(price, body)
        return self.respond(202, price.to_dict())

    def _check_limits(self, price, body):
        products = self.catalog.search_products({"price_id": price.price_id})
        price.status = products.get("status", price.status)
        if price.is_final():
            self.log.info("%s is final, leaving it as it is", price.label())
        if not price.amount_cents:
            raise BadRequest("amount_cents is required")
        self.log.debug("export price %s, amount_cents=%s", price.price_id, price.amount_cents)
        for item in body.get("items", []):
            self.catalog.get_product({"price_id": price.price_id, "item": item})
        return price
