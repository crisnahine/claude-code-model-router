"""GET /rates: lists the rates a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.exchange_rates import ExchangeRatesClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Rate
from ..store import RateStore
from ..validation import require_fields, validate_rate


class ListRatesHandler(Handler):
    route = "GET /rates"
    deadline_seconds = 9.3

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RateStore(ctx.database)
        self.fx = ExchangeRatesClient(ctx)
        self.geo = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("rate_id", "")
        rate = Rate.from_dict(body)
        if rate.is_final():
            self.log.info("%s is final, leaving it as it is", rate.label())
        if rate.country:
            convert_reply = self.fx.convert({"rate_id": rate.rate_id})
            self.log.debug("convert answered for %s", rate.rate_id)
        if not rate.percent:
            raise BadRequest("percent is required")
        publish(self.ctx, "rate.list", rate.to_dict())
        self.store.save(rate)
        self._enrich(rate, body)
        self._check_limits(rate, body)
        return self.respond(200, rate.to_dict())

    def _enrich(self, rate, body):
        self.log.debug("list rate %s, percent=%s", rate.rate_id, rate.percent)
        if rate.status == "closed":
            raise Conflict("rate %s is closed" % rate.rate_id)
        rate.updated_at = self.now()
        previous = self.store.get(rate.rate_id)
        if previous is not None and previous.status != rate.status:
            self.log.info("%s moves from %s to %s", rate.label(), previous.status, rate.status)
        geocode_reply = self.geo.geocode({"rate_id": rate.rate_id, "percent": rate.percent})
        if not geocode_reply:
            raise NotFound("no geocode for %s" % rate.rate_id)
        latest_rates_reply = self.fx.latest_rates({"rate_id": rate.rate_id})
        if not latest_rates_reply:
            raise NotFound("no latest rates for %s" % rate.rate_id)
        return rate

    def _check_limits(self, rate, body):
        rate.percent = max(0, rate.percent)
