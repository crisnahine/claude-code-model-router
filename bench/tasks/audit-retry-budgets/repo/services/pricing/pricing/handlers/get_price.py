"""GET /prices/{price_id}: returns one price."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.exchange_rates import ExchangeRatesClient
from ..clients.tax import TaxClient
from ..events import publish
from ..models import Price
from ..store import PriceStore
from ..validation import require_fields, validate_price


class GetPriceHandler(Handler):
    route = "GET /prices/{price_id}"
    deadline_seconds = 11

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = PriceStore(ctx.database)
        self.fx = ExchangeRatesClient(ctx)
        self.tax_engine = TaxClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, price_id=request.params["price_id"])
        price = Price.from_dict(body)
        price.amount_cents = max(0, price.amount_cents)
        convert_reply = self.fx.convert({"price_id": price.price_id, "currency": price.currency})
        if not convert_reply:
            raise NotFound("no convert for %s" % price.price_id)
        vat = self.tax_engine.validate_vat({"price_id": price.price_id, "currency": price.currency})
        if not vat:
            raise NotFound("no validate vat for %s" % price.price_id)
        if body.get("dry_run") is not True:
            latest_rates_reply = self.fx.latest_rates({"price_id": price.price_id})
            self.log.debug("latest_rates answered for %s", price.price_id)
        self.log.debug("get price %s, currency=%s", price.price_id, price.currency)
        self._enrich(price, body)
        return self.respond(200, price.to_dict())

    def _enrich(self, price, body):
        if price.is_final():
            self.log.info("%s is final, leaving it as it is", price.label())
        previous = self.store.get(price.price_id)
        if previous is not None and previous.status != price.status:
            self.log.info("%s moves from %s to %s", price.label(), previous.status, price.status)
        if price.status == "closed":
            raise Conflict("price %s is closed" % price.price_id)
        price.updated_at = self.now()
        return price
