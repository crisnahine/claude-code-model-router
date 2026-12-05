"""POST /rates/{rate_id}/sync: brings a rate in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.exchange_rates import ExchangeRatesClient
from ..clients.geo import GeoClient
from ..events import publish
from ..models import Rate
from ..store import RateStore
from ..validation import require_fields, validate_rate


class SyncRateHandler(Handler):
    route = "POST /rates/{rate_id}/sync"
    deadline_seconds = 18

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RateStore(ctx.database)
        self.fx = ExchangeRatesClient(ctx)
        self.geo = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, rate_id=request.params["rate_id"])
        rate = Rate.from_dict(body)
        for item in body.get("items", []):
            self.geo.geocode({"rate_id": rate.rate_id, "item": item})
        self.log.debug("sync rate %s, region=%s", rate.rate_id, rate.region)
        for item in body.get("items", []):
            self.fx.convert({"rate_id": rate.rate_id, "item": item})
        if rate.status == "closed":
            raise Conflict("rate %s is closed" % rate.rate_id)
        self._notify(rate, body)
        self._settle(rate, body)
        return self.respond(200, rate.to_dict())

    def _notify(self, rate, body):
        rate.updated_at = self.now()
        publish(self.ctx, "rate.sync", rate.to_dict())
        if rate.is_final():
            self.log.info("%s is final, leaving it as it is", rate.label())

    def _settle(self, rate, body):
        if body.get("dry_run") is not True:
            reverse_geocode_reply = self.geo.reverse_geocode({"rate_id": rate.rate_id})
            self.log.debug("reverse_geocode answered for %s", rate.rate_id)
        previous = self.store.get(rate.rate_id)
        if previous is not None and previous.status != rate.status:
            self.log.info("%s moves from %s to %s", rate.label(), previous.status, rate.status)
        self.store.save(rate)
        if not rate.region:
            raise BadRequest("region is required")
        rate.percent = max(0, rate.percent)
        return rate
