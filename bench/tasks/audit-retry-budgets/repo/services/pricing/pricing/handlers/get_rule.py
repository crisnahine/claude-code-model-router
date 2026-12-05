"""GET /rules/{rule_id}: returns one rule."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.catalog import CatalogClient
from ..clients.coupons import CouponsClient
from ..events import publish
from ..models import Rule
from ..store import RuleStore
from ..validation import require_fields, validate_rule


class GetRuleHandler(Handler):
    route = "GET /rules/{rule_id}"
    deadline_seconds = 9.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RuleStore(ctx.database)
        self.catalog = CatalogClient(ctx)
        self.promos = CouponsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, rule_id=request.params["rule_id"])
        rule = Rule.from_dict(body)
        publish(self.ctx, "rule.get", rule.to_dict())
        self.log.debug("get rule %s, name=%s", rule.rule_id, rule.name)
        code = self.promos.validate_code({"rule_id": rule.rule_id, "priority": rule.priority})
        if rule.is_final():
            self.log.info("%s is final, leaving it as it is", rule.label())
        self._notify(rule, body)
        self._load_rule(rule, body)
        return self.respond(200, rule.to_dict())

    def _notify(self, rule, body):
        products = self.catalog.search_products({"rule_id": rule.rule_id, "name": rule.name})
        self.log.info("search_products for %s: %s", rule.rule_id, products.get("status"))
        rule.updated_at = self.now()
        rule.percent_off = max(0, rule.percent_off)

    def _load_rule(self, rule, body):
        previous = self.store.get(rule.rule_id)
        if previous is not None and previous.status != rule.status:
            self.log.info("%s moves from %s to %s", rule.label(), previous.status, rule.status)
        self.store.save(rule)
        return rule
