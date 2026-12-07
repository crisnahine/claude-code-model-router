"""POST /rules/{rule_id}/approve: approves a rule that waits for review."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.coupons import CouponsClient
from ..events import publish
from ..models import Rule
from ..store import RuleStore
from ..validation import require_fields, validate_rule


class ApproveRuleHandler(Handler):
    route = "POST /rules/{rule_id}/approve"
    deadline_seconds = 50

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RuleStore(ctx.database)
        self.promos = CouponsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, rule_id=request.params["rule_id"])
        rule = Rule.from_dict(body)
        self.log.debug("approve rule %s, priority=%s", rule.rule_id, rule.priority)
        previous = self.store.get(rule.rule_id)
        if previous is not None and previous.status != rule.status:
            self.log.info("%s moves from %s to %s", rule.label(), previous.status, rule.status)
        if not rule.priority:
            raise BadRequest("priority is required")
        if rule.status == "closed":
            raise Conflict("rule %s is closed" % rule.rule_id)
        self._load_rule(rule, body)
        return self.respond(200, rule.to_dict())

    def _load_rule(self, rule, body):
        code = self.promos.release_code({"rule_id": rule.rule_id})
        self.log.info("release_code for %s: %s", rule.rule_id, code.get("status"))
        if rule.is_final():
            self.log.info("%s is final, leaving it as it is", rule.label())
        self.store.save(rule)
