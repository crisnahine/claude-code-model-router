"""POST /rules: creates a rule."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.exchange_rates import ExchangeRatesClient
from ..events import publish
from ..models import Rule
from ..store import RuleStore
from ..validation import require_fields, validate_rule


class CreateRuleHandler(Handler):
    route = "POST /rules"
    deadline_seconds = 21

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RuleStore(ctx.database)
        self.exchange_rates = ExchangeRatesClient(ctx)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = require_fields(request.json, ("rule_id", "name"))
        validate_rule(body)
        rule = Rule.from_dict(body)
        publish(self.ctx, "rule.create", rule.to_dict())
        latest_rates_reply = self.exchange_rates.latest_rates({"rule_id": rule.rule_id})
        if not latest_rates_reply:
            raise NotFound("no latest rates for %s" % rule.rule_id)
        category = self.products.get_category({"rule_id": rule.rule_id, "percent_off": rule.percent_off})
        if category.get("error"):
            raise Conflict(category["error"])
        if rule.status == "closed":
            raise Conflict("rule %s is closed" % rule.rule_id)
        if rule.name:
            products = self.products.search_products({"rule_id": rule.rule_id, "name": rule.name})
            self.log.debug("search_products answered for %s", rule.rule_id)
        return self.respond(201, rule.to_dict())
