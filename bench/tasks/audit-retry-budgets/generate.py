"""Writes this task's repo/, solution/, right/ and wrong/ from a fixed seed, then reads the written repo back by the rules
in RETRY_BUDGETS.md, with code of its own, and stops unless that reading gives the same list. Run: python3 generate.py"""
import ast
import json
import random
import shutil
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261205
ANSWER = "RETRY_AUDIT.json"
DEFAULTS = {"attempts": 3, "timeout": 2000, "backoff": 200, "multiplier": Fraction(2), "max_backoff": 2000}
LIB_DEADLINE = 10000
HELPER_ATTEMPTS, HELPER_PAUSE = 2, 500

SERVICES = [
    ("accounts", "identity", ["identity", "notifications", "billing", "documents"],
     {"account": ["account_id", "email", "plan", "seats", "country", "status"],
      "member": ["member_id", "account_id", "email", "role", "status"]}),
    ("billing", "revenue", ["ledger", "payments", "tax", "notifications", "accounts"],
     {"charge": ["charge_id", "account_id", "amount_cents", "currency", "status"],
      "credit": ["credit_id", "account_id", "amount_cents", "reason", "status"]}),
    ("catalog", "catalog", ["pricing", "inventory", "media", "search"],
     {"product": ["product_id", "sku", "title", "category", "status"],
      "variant": ["variant_id", "product_id", "sku", "color", "status"]}),
    ("checkout", "checkout", ["payments", "pricing", "inventory", "tax", "fraud", "coupons"],
     {"cart": ["cart_id", "customer_id", "currency", "total_cents", "status"],
      "session": ["session_id", "cart_id", "customer_id", "step", "status"]}),
    ("coupons", "growth", ["accounts", "orders", "loyalty"],
     {"coupon": ["coupon_id", "code", "percent_off", "max_uses", "status"],
      "redemption": ["redemption_id", "coupon_id", "order_id", "customer_id", "status"]}),
    ("delivery", "logistics", ["geo", "orders", "notifications", "address_check"],
     {"slot": ["slot_id", "depot_id", "starts_at", "capacity", "status"],
      "route": ["route_id", "depot_id", "driver_id", "stops", "status"]}),
    ("documents", "platform", ["object_store", "accounts", "mail_relay"],
     {"document": ["document_id", "account_id", "kind", "size_bytes", "status"],
      "template": ["template_id", "name", "locale", "version", "status"]}),
    ("fraud", "risk", ["accounts", "geo", "orders", "payments"],
     {"assessment": ["assessment_id", "order_id", "score", "decision", "status"],
      "case": ["case_id", "order_id", "analyst", "priority", "status"]}),
    ("geo", "logistics", ["maps_api", "address_check", "object_store"],
     {"place": ["place_id", "name", "country", "postcode", "status"],
      "zone": ["zone_id", "name", "country", "radius_m", "status"]}),
    ("identity", "identity", ["accounts", "sms_gateway", "mail_relay"],
     {"login": ["login_id", "user_id", "method", "ip", "status"],
      "token": ["token_id", "user_id", "scope", "expires_at", "status"]}),
    ("inventory", "catalog", ["catalog", "orders", "notifications"],
     {"stock": ["stock_id", "sku", "warehouse", "quantity", "status"],
      "transfer": ["transfer_id", "sku", "source", "quantity", "status"]}),
    ("invoicing", "revenue", ["billing", "tax", "documents", "mail_relay", "ledger"],
     {"invoice": ["invoice_id", "account_id", "total_cents", "currency", "status"],
      "reminder": ["reminder_id", "invoice_id", "channel", "attempt", "status"]}),
    ("ledger", "revenue", ["exchange_rates", "accounts", "documents"],
     {"entry": ["entry_id", "account_id", "amount_cents", "currency", "status"],
      "period": ["period_id", "month", "closed_by", "entries", "status"]}),
    ("loyalty", "growth", ["accounts", "orders", "notifications", "ledger"],
     {"member": ["member_id", "customer_id", "tier", "points", "status"],
      "reward": ["reward_id", "member_id", "points", "kind", "status"]}),
    ("media", "catalog", ["object_store", "catalog", "search"],
     {"asset": ["asset_id", "owner_id", "mime_type", "size_bytes", "status"],
      "album": ["album_id", "owner_id", "title", "assets", "status"]}),
    ("notifications", "platform", ["mail_relay", "sms_gateway", "accounts", "documents"],
     {"message": ["message_id", "recipient", "channel", "template", "status"],
      "preference": ["preference_id", "customer_id", "channel", "opted_in", "status"]}),
    ("orders", "checkout", ["inventory", "payments", "shipping", "notifications", "pricing"],
     {"order": ["order_id", "customer_id", "total_cents", "currency", "status"],
      "rma": ["rma_id", "order_id", "reason", "items", "status"]}),
    ("payments", "payments", ["fraud", "ledger", "exchange_rates", "accounts"],
     {"payment": ["payment_id", "order_id", "amount_cents", "currency", "status"],
      "payout": ["payout_id", "merchant_id", "amount_cents", "currency", "status"]}),
    ("pricing", "catalog", ["catalog", "exchange_rates", "coupons", "tax"],
     {"price": ["price_id", "sku", "amount_cents", "currency", "status"],
      "rule": ["rule_id", "name", "percent_off", "priority", "status"]}),
    ("recommendations", "growth", ["catalog", "orders", "search", "accounts"],
     {"feed": ["feed_id", "customer_id", "slot", "size", "status"],
      "experiment": ["experiment_id", "name", "variant", "traffic", "status"]}),
    ("reviews", "catalog", ["catalog", "orders", "accounts", "notifications"],
     {"review": ["review_id", "product_id", "customer_id", "rating", "status"],
      "report": ["report_id", "review_id", "reporter_id", "reason", "status"]}),
    ("search", "catalog", ["catalog", "media", "pricing"],
     {"query": ["query_id", "text", "locale", "page", "status"],
      "synonym": ["synonym_id", "term", "locale", "weight", "status"]}),
    ("shipping", "logistics", ["geo", "delivery", "address_check", "documents"],
     {"shipment": ["shipment_id", "order_id", "carrier", "weight_g", "status"],
      "label": ["label_id", "shipment_id", "carrier", "format", "status"]}),
    ("tax", "revenue", ["geo", "exchange_rates", "address_check"],
     {"rate": ["rate_id", "country", "region", "percent", "status"],
      "filing": ["filing_id", "country", "period", "total_cents", "status"]}),
]

CLIENT_OPS = {
    "accounts": ["get_account", "update_profile", "list_members", "close_account"],
    "billing": ["create_charge", "get_balance", "list_charges", "apply_credit"],
    "catalog": ["get_product", "list_variants", "search_products", "get_category"],
    "coupons": ["validate_code", "redeem", "release_code"],
    "delivery": ["book_slot", "cancel_slot", "track"],
    "documents": ["render_pdf", "store", "fetch"],
    "fraud": ["score_order", "report_chargeback", "review_status"],
    "geo": ["geocode", "reverse_geocode", "distance"],
    "identity": ["verify_token", "lookup_user", "issue_session"],
    "inventory": ["reserve", "release", "stock_level", "adjust"],
    "ledger": ["post_entry", "balance", "reverse_entry"],
    "loyalty": ["points_balance", "earn_points", "redeem_points"],
    "media": ["upload", "thumbnail", "delete_asset"],
    "notifications": ["send_email", "send_sms", "push"],
    "orders": ["get_order", "update_status", "list_orders"],
    "payments": ["authorize", "capture", "refund", "void"],
    "pricing": ["quote", "price_list", "apply_rules"],
    "search": ["query", "index_document", "suggest"],
    "shipping": ["rates", "create_label", "track_parcel"],
    "tax": ["calculate", "validate_vat", "rates_for"],
    "maps_api": ["geocode_address", "route_matrix"],
    "address_check": ["verify_address", "normalize"],
    "exchange_rates": ["convert", "latest_rates"],
    "object_store": ["put_object", "get_object", "delete_object"],
    "mail_relay": ["deliver", "bounce_status"],
    "sms_gateway": ["send_text", "delivery_report"],
}
ALIASES = {"ledger": "books", "notifications": "notifier", "payments": "psp", "pricing": "prices", "inventory": "stock",
           "documents": "docs", "object_store": "storage", "mail_relay": "mailer", "sms_gateway": "sms",
           "exchange_rates": "fx", "address_check": "addresses", "maps_api": "maps", "identity": "auth",
           "accounts": "account_service", "catalog": "products", "orders": "order_service", "tax": "tax_engine",
           "fraud": "risk", "geo": "locator", "search": "finder", "coupons": "promos", "shipping": "carrier_rates",
           "loyalty": "rewards", "billing": "billing_api", "delivery": "dispatch", "media": "assets"}
EXTERNAL = {"maps_api": "https://maps.example.com/v2", "address_check": "https://addresses.example.com/api",
            "exchange_rates": "https://fx.example.com/v1", "object_store": "https://objects.example.com",
            "mail_relay": "https://relay.example.com/v3", "sms_gateway": "https://sms.example.com/api"}
VERBS = [  # verb, http method, route suffix, list-like, what it does
    ("create", "POST", "", False, "creates {e}"),
    ("get", "GET", "/{id}", False, "returns one {n}"),
    ("list", "GET", "", True, "lists the {ep} a caller may see"),
    ("update", "PATCH", "/{id}", False, "changes the fields a caller sends on {e}"),
    ("cancel", "POST", "/{id}/cancel", False, "cancels {e} that is still open"),
    ("export", "POST", "/export", True, "exports {ep} for a date range"),
    ("sync", "POST", "/{id}/sync", False, "brings {e} in line with the services it depends on"),
    ("approve", "POST", "/{id}/approve", False, "approves {e} that waits for review"),
]
INT_FIELDS = {"amount_cents", "total_cents", "quantity", "seats", "capacity", "stops", "size_bytes", "entries", "points",
              "priority", "traffic", "rating", "page", "weight", "weight_g", "version", "attempt", "max_uses",
              "percent_off", "radius_m", "size", "slot", "items", "assets", "score", "percent", "step"}
BOOL_FIELDS = {"opted_in"}
SHADOW = {"list", "status", "type", "id", "filter", "format", "next", "iter", "sum", "min", "max", "input", "store",
          "fetch", "release", "query", "track", "balance", "rates", "push", "quote", "void", "refund", "normalize",
          "redeem", "reserve", "adjust", "capture", "authorize", "upload", "thumbnail", "distance", "geocode",
          "convert", "deliver", "calculate"}


def camel(snake):
    return "".join(part.capitalize() for part in snake.split("_"))


def plural(word):
    return word[:-1] + "ies" if word.endswith("y") else word + "s"


def ms_text(ms):
    return format((Decimal(ms.numerator) / Decimal(ms.denominator)).normalize(), "f") if isinstance(ms, Fraction) \
        else str(ms)


def seconds_text(ms):
    return format((Decimal(int(ms)) / 1000).normalize(), "f")


# ---- the model --------------------------------------------------------------------------------------------------

@dataclass
class Op:
    name: str
    base: dict = field(default_factory=dict)
    prod: dict = field(default_factory=dict)
    staging: dict = field(default_factory=dict)
    pinned: dict = field(default_factory=dict)
    tries: int = 1


@dataclass
class Client:
    name: str
    ops: list
    base: dict = field(default_factory=dict)
    prod: dict = field(default_factory=dict)
    staging: dict = field(default_factory=dict)
    dev: dict = field(default_factory=dict)

    def op(self, name):
        return next(o for o in self.ops if o.name == name)


@dataclass
class Call:
    client: str
    op: str
    mode: str = "direct"
    retry: dict = field(default_factory=dict)


@dataclass
class HandlerSpec:
    verb: str
    entity: str
    base: bool = False
    own: object = None
    prod: object = None
    staging: object = None
    methods: dict = field(default_factory=dict)
    attrs: dict = field(default_factory=dict)
    planted: str = ""

    @property
    def cls(self):
        return f"{camel(self.verb)}{camel(plural(self.entity) if self.listy else self.entity)}Handler"

    @property
    def listy(self):
        return next(v for v in VERBS if v[0] == self.verb)[3]

    @property
    def module(self):
        return f"{self.verb}_{plural(self.entity) if self.listy else self.entity}"

    def calls(self):
        return [(m, c) for m, calls in self.methods.items() for c in calls]


@dataclass
class Service:
    name: str
    team: str
    entities: dict
    clients: dict
    ms_config: bool
    ms_deadline: bool
    base_deadline: object = None
    handlers: list = field(default_factory=list)
    locked: set = field(default_factory=set)

    @property
    def base_cls(self):
        return f"{camel(self.name)}Handler"


def settings(svc, call, prod=True, pinned=True, op_base=True, staging=False):
    client = svc.clients[call.client]
    op = client.op(call.op)
    s = dict(DEFAULTS)
    s.update(client.base)
    if prod:
        s.update(client.prod)
    if staging:
        s.update(client.staging)
    if op_base:
        s.update(op.base)
    if prod:
        s.update(op.prod)
    if staging:
        s.update(op.staging)
    if pinned:
        s.update(op.pinned)
    return s


def one_call(s, backoff=True, last_backoff=False, cap=True):
    a, t, b, m, c = s["attempts"], s["timeout"], s["backoff"], Fraction(s["multiplier"]), s["max_backoff"]
    waits = [b * m ** (k - 1) for k in range(1, a + last_backoff)]
    return a * t + (sum(min(x, c) if cap else x for x in waits) if backoff else 0)


def call_time(svc, call, prod=True, pinned=True, wrapper=True, helper_attempts=HELPER_ATTEMPTS, loop_factor=1,
              op_base=True, staging=False, backoff=True, last_backoff=False, cap=True):
    op = svc.clients[call.client].op(call.op)
    inner = Fraction(one_call(settings(svc, call, prod, pinned, op_base, staging), backoff, last_backoff, cap)) \
        * (op.tries if wrapper else 1)
    if call.mode == "retry":
        a = call.retry.get("attempts", helper_attempts)
        p = call.retry.get("pause", HELPER_PAUSE)
        return a * inner + (a - 1) * p
    return inner * (loop_factor if call.mode == "loop" else 1)


def deadline(svc, h, prod=True, base_class=True, staging=False):
    if staging and h.staging is not None:
        return h.staging
    if prod and h.prod is not None:
        return h.prod
    if h.own is not None:
        return h.own
    if h.base and base_class:
        return svc.base_deadline
    return LIB_DEADLINE


def site(svc, h, method, call):
    return (svc.name, f"services/{svc.name}/{svc.name}/handlers/{h.module}.py", method, f"{call.client}.{call.op}")


def over(services, **rules):
    out = []
    dl_rules = {k: rules.pop(k) for k in ("base_class",) if k in rules}
    for svc in services:
        for h in svc.handlers:
            d = deadline(svc, h, prod=rules.get("prod", True), staging=rules.get("staging", False), **dl_rules)
            for method, call in h.calls():
                if call_time(svc, call, **rules) > d:
                    out.append(site(svc, h, method, call))
    return sorted(set(out))


def timings(services):
    """Each call site's longest time, its handler's deadline and the number of call sites in its handler."""
    out = {}
    for svc in services:
        for h in svc.handlers:
            d = deadline(svc, h)
            for method, call in h.calls():
                key = site(svc, h, method, call)
                w = max(call_time(svc, call), out[key][0] if key in out else 0)
                out[key] = (w, d, len(h.calls()), svc, h, call)
    return out


def deciding_detail(svc, h, call):
    """For an over-budget call, the stated rules a reading could get wrong and so find it within its deadline."""
    d = deadline(svc, h)
    lower = {"backoff left out": call_time(svc, call, backoff=False),
             "service.yaml only": call_time(svc, call, prod=False),
             "operation keys missed": call_time(svc, call, op_base=False),
             "client's own retry loop missed": call_time(svc, call, wrapper=False),
             "retry_call missed": call_time(svc, Call(call.client, call.op))}
    out = [k for k, v in lower.items() if v <= d]
    if deadline(svc, h, prod=False) >= call_time(svc, call):
        out.append("deadline override missed")
    if deadline(svc, h, base_class=False) >= call_time(svc, call):
        out.append("base class deadline missed")
    return out


# ---- building ---------------------------------------------------------------------------------------------------

def random_retry_settings(rng, keys):
    s = {}
    for key in keys:
        if key == "attempts":
            s[key] = rng.choice([2, 2, 3, 3, 3, 4, 5])
        elif key == "timeout":
            s[key] = rng.randrange(300, 4100, 100)
        elif key == "backoff":
            s[key] = rng.randrange(50, 450, 50)
        elif key == "multiplier":
            s[key] = rng.choice([Fraction(1), Fraction(3, 2), Fraction(2), Fraction(2)])
        elif key == "max_backoff":
            s[key] = rng.choice([1000, 2000, 4000])
    return s


def build(rng):
    services = []
    for name, team, client_names, entities in SERVICES:
        clients = {}
        for cname in client_names:
            ops = [Op(o) for o in CLIENT_OPS[cname]]
            c = Client(cname, ops)
            c.base = random_retry_settings(rng, rng.sample(["attempts", "timeout", "backoff", "multiplier",
                                                            "max_backoff"], rng.randint(1, 4)))
            for op in ops:
                if rng.random() < 0.4:
                    op.base = random_retry_settings(rng, rng.sample(["attempts", "timeout"], rng.randint(1, 2)))
                if rng.random() < 0.08:
                    op.prod = random_retry_settings(rng, ["timeout"])
                if rng.random() < 0.08:
                    op.pinned = {"attempts": 1} if rng.random() < 0.5 else {"timeout": rng.randrange(500, 2500, 500)}
                if rng.random() < 0.08:
                    op.tries = 2
            if rng.random() < 0.35:
                c.prod = random_retry_settings(rng, rng.sample(["attempts", "timeout", "backoff"], rng.randint(1, 2)))
            if rng.random() < 0.4:
                c.staging = {"attempts": rng.choice([4, 5, 6]), "timeout": rng.randrange(2000, 6000, 500)}
            c.dev = {"attempts": 1, "timeout": rng.choice([5000, 10000, 30000])}
            clients[cname] = c
        svc = Service(name, team, entities, clients, ms_config=rng.random() < 0.35, ms_deadline=rng.random() < 0.3)
        if rng.random() < 0.5:
            svc.base_deadline = rng.choice([15000, 20000, 30000, 60000])
        services.append(svc)
    return services


def free_combo(svc, rng):
    used = {(h.verb, h.entity) for h in svc.handlers}
    combos = [(v[0], e) for e in svc.entities for v in VERBS if (v[0], e) not in used]
    return rng.choice(combos)


def method_names(entity, rng, count):
    pool = [f"_load_{entity}", "_check_limits", "_enrich", "_notify", "_record", "_settle", f"_refresh_{entity}",
            "_publish"]
    return ["handle"] + rng.sample(pool, count - 1)


def pick_deadline(rng, lo, hi, steps=(500,)):
    """A random multiple of the first of steps that has one strictly inside (lo, hi), or None."""
    for step in steps:
        first = int(lo // step) + 1
        last = int(-(-hi // step)) - 1
        if first <= last:
            return rng.randint(first, last) * step
    return None


FINE = (500, 100, 50, 10)


def clean_deadline(rng, worst):
    need = worst / Fraction(rng.choice([45, 55, 65, 75, 80]), 100)
    for step in (500, 1000, 5000):
        limit = {500: 10000, 1000: 30000, 5000: 10 ** 9}[step]
        value = -(-need // step) * step
        if value <= limit:
            return int(value)
    raise AssertionError


VIOLATIONS = ["plain", "plain", "plain-ms", "plain-ms", "prod-raises", "prod-raises", "prod-raises", "wrapper",
              "wrapper", "helper", "helper", "prod-deadline", "prod-deadline", "op-attempts", "base-small",
              "plain", "plain", "helper", "op-attempts"]
PER_SERVICE = [0] * 10 + [1] * 10 + [2] * 3 + [3]  # over-budget sites per service, dealt out at random
TIGHT = 7  # violations planted 1 to 5% over their deadline
NEAR_MISSES = ["prod-lowers", "prod-lowers", "base-big", "base-big", "helper-default", "helper-default", "loop", "loop",
               "pinned", "staging", "staging", "prod-deadline-up"]


def plant(rng, svc, kind, tight=False):
    """Adds one handler whose call is over budget (or, for a near miss, just within it) for the reason `kind` names."""
    free = [c for c in svc.clients if c not in svc.locked]
    for _ in range(400):
        cname = rng.choice(free)
        client = svc.clients[cname]
        op = rng.choice(client.ops)
        saved = (dict(client.base), dict(client.prod), dict(client.staging),
                 dict(op.base), dict(op.prod), dict(op.staging), dict(op.pinned), op.tries)
        verb, entity = free_combo(svc, rng)
        h = HandlerSpec(verb, entity, planted=kind)
        call = Call(cname, op.name)
        op.prod, op.pinned, op.tries = {}, {}, 1
        if kind in ("plain", "plain-ms", "prod-deadline", "base-small", "loop", "helper", "helper-default",
                    "prod-deadline-up", "base-big", "wrapper"):
            op.base = {"attempts": rng.choice([3, 3, 4, 5]), "timeout": rng.randrange(1500, 4100, 100)}
            if kind == "base-big":
                op.base = {"attempts": 4, "timeout": rng.randrange(2700, 4100, 100)}
            if kind in ("helper-default", "helper", "loop"):
                op.base = {"attempts": rng.choice([1, 2]), "timeout": rng.randrange(800, 2200, 100)}
        if kind == "prod-raises":
            op.base = {"attempts": rng.choice([2, 3])}
            raise_key = rng.choice(["timeout", "attempts"])
            if raise_key == "timeout":
                client.base["timeout"] = rng.randrange(1000, 2000, 100)
                target = rng.choice([client.prod, op.prod])
                target["timeout"] = client.base["timeout"] + rng.randrange(800, 1600, 100)
                if target is client.prod:
                    op.prod = {}
            else:
                op.prod = {"attempts": op.base["attempts"] + rng.choice([2, 3])}
                client.base["timeout"] = rng.randrange(1000, 2000, 100)
        if kind == "op-attempts":
            client.base["attempts"] = 2
            client.base["timeout"] = rng.randrange(900, 1600, 100)
            client.prod.pop("attempts", None)
            op.base = {"attempts": rng.choice([4, 5])}
        if kind == "prod-lowers":
            op.base = {"attempts": 5, "timeout": rng.randrange(1500, 2500, 100)}
            op.prod = {"attempts": rng.choice([2, 3])}
        if kind == "pinned":
            op.base = {"attempts": 4, "timeout": rng.randrange(1500, 2500, 100)}
            op.pinned = {"attempts": 1}
        if kind == "staging":
            op.base = {"attempts": 2, "timeout": rng.randrange(1500, 2500, 100)}
            op.staging = {"attempts": 5, "timeout": op.base["timeout"] + 1000}
        if kind == "wrapper":
            op.tries = 2
        if kind in ("plain", "plain-ms", "prod-deadline", "loop", "helper", "helper-default", "prod-deadline-up",
                    "wrapper", "prod-lowers", "pinned", "staging") and rng.random() < 0.5:
            client.base.update(op.base)  # the same numbers for the whole client
            op.base = {}
            if kind == "staging":
                client.staging.update(op.staging)
                op.staging = {}
        if kind in ("helper", "helper-default"):
            call.mode = "retry"
        if kind == "loop":
            call.mode = "loop"

        w = call_time(svc, call)
        ok = True
        hi = w * Fraction(100, 101) if tight else w * Fraction(97, 100)
        band = w * Fraction(100, 105) if tight else w * Fraction(6, 10)
        steps = FINE if tight else (500, 100)
        near_hi = w * Fraction(10, 7)
        if kind in ("plain", "plain-ms", "prod-raises", "op-attempts", "wrapper", "helper"):
            lo = {"prod-raises": call_time(svc, call, prod=False), "op-attempts": call_time(svc, call, op_base=False),
                  "wrapper": call_time(svc, call, wrapper=False), "helper": call_time(svc, call, helper_attempts=1),
                  }.get(kind, call_time(svc, call, backoff=False) if tight else 0)
            d = pick_deadline(rng, max(lo if tight else lo * Fraction(103, 100), band, 2000), hi, steps)
            ok = d is not None
            h.own = d
        elif kind == "prod-deadline":
            h.own = clean_deadline(rng, w)
            d = pick_deadline(rng, max(band, 2000), hi, steps)
            ok = d is not None
            h.prod = d
        elif kind == "base-small":
            d = pick_deadline(rng, max(band, 2000), hi, steps)
            ok = d is not None and svc.base_deadline is None
            h.base, svc.base_deadline = True, d
        elif kind == "base-big":
            ok = svc.base_deadline is not None and w > LIB_DEADLINE * Fraction(103, 100) \
                and w < svc.base_deadline * Fraction(97, 100)
            h.base = True
        elif kind in ("prod-lowers", "pinned", "staging", "helper-default", "loop"):
            misread = {"prod-lowers": call_time(svc, call, prod=False), "pinned": call_time(svc, call, pinned=False),
                       "staging": call_time(svc, call, staging=True),
                       "helper-default": call_time(svc, call, helper_attempts=3),
                       "loop": call_time(svc, call, loop_factor=2)}[kind]
            d = pick_deadline(rng, w * Fraction(100, 99), min(misread, near_hi), FINE)
            ok, h.own = d is not None, d
        elif kind == "prod-deadline-up":
            own = pick_deadline(rng, w * Fraction(6, 10), w * Fraction(97, 100), (500, 100))
            up = pick_deadline(rng, w * Fraction(100, 99), near_hi, FINE)
            ok, h.own, h.prod = own is not None and up is not None, own, up
        if ok and h.own is not None and h.prod is None and rng.random() < 0.25 and kind not in ("base-small",):
            h.prod = h.own  # a production entry that repeats the class's value
        if ok and h.own is not None and svc.base_deadline is not None and rng.random() < 0.6:
            h.base = True
        if ok:
            methods = method_names(entity, rng, rng.randint(1, 3))
            h.methods = {m: [] for m in methods}
            h.methods[rng.choice(methods)].append(call)
            h.attrs = {cname: ALIASES[cname] if rng.random() < 0.5 else cname}
            svc.handlers.append(h)
            svc.locked.add(cname)
            return h, site(svc, h, next(m for m, cs in h.methods.items() if call in cs), call)
        (client.base, client.prod, client.staging, op.base, op.prod, op.staging, op.pinned, op.tries) = saved
    raise AssertionError(f"could not plant {kind} in {svc.name}")


def random_call(rng, svc, taken):
    for _ in range(50):
        cname = rng.choice(list(svc.clients))
        op = rng.choice(svc.clients[cname].ops).name
        if (cname, op) not in taken:
            mode = rng.choices(["direct", "loop", "retry"], [80, 10, 10])[0]
            retry = {}
            if mode == "retry":
                retry = rng.choice([{}, {"attempts": rng.choice([2, 3])}, {"pause": rng.choice([100, 250, 1000])}])
            return Call(cname, op, mode, retry)
    return None


CALL_COUNTS = [1, 2, 2, 3, 3, 3, 4]


def misreads(svc, call):
    """The times a reading that gets one stated rule wrong gives a call, where that is longer than the right one."""
    w = call_time(svc, call)
    alts = {"last-backoff": call_time(svc, call, last_backoff=True), "no-cap": call_time(svc, call, cap=False),
            "no-production": call_time(svc, call, prod=False), "staging": call_time(svc, call, staging=True),
            "no-pinned": call_time(svc, call, pinned=False), "loop": call_time(svc, call, loop_factor=2),
            "helper-default": call_time(svc, call, helper_attempts=3)}
    return {k: v for k, v in alts.items() if v > w}


def float_exact(svc, call):
    """Whether each term of the call's time is a whole number of eighths of a second, which float seconds add exactly."""
    s = settings(svc, call)
    m = Fraction(s["multiplier"])
    terms = [s["timeout"]] + [min(s["backoff"] * m ** (k - 1), s["max_backoff"]) for k in range(1, s["attempts"])]
    return call.mode == "direct" and all(Fraction(x) % 125 == 0 for x in terms)


def set_deadline(rng, h, d):
    if rng.random() < 0.3:
        h.prod = d
    else:
        h.own, h.prod = d, None


def fill(rng, services):
    ties = set()
    for svc in services:
        for h in svc.handlers:  # a planted handler makes other calls too, each within its deadline
            d = deadline(svc, h)
            want = rng.choice(CALL_COUNTS)
            for _ in range(40):
                if len(h.calls()) >= want:
                    break
                call = random_call(rng, svc, {(c.client, c.op) for _, c in h.calls()})
                if call and call_time(svc, call) * 100 <= d * 99:
                    h.methods[rng.choice(list(h.methods))].append(call)
                    h.attrs.setdefault(call.client, ALIASES[call.client] if rng.random() < 0.5 else call.client)
        for _ in range(rng.randint(4, 5)):
            verb, entity = free_combo(svc, rng)
            h = HandlerSpec(verb, entity)
            methods = method_names(entity, rng, rng.randint(1, 3))
            h.methods = {m: [] for m in methods}
            for _ in range(rng.choice(CALL_COUNTS)):
                m = rng.choice(methods)
                call = random_call(rng, svc, {(c.client, c.op) for c in h.methods[m]})
                if call:
                    h.methods[m].append(call)
                    h.attrs.setdefault(call.client, ALIASES[call.client] if rng.random() < 0.5 else call.client)
            worst = max([call_time(svc, c) for _, c in h.calls()] + [call_time(svc, c, prod=False) for _, c in h.calls()]
                        + [Fraction(1)])
            need = worst * Fraction(5, 4)
            h.base = svc.base_deadline is not None and rng.random() < 0.6
            if h.base and svc.base_deadline >= need and rng.random() < 0.5:
                h.own = None
            elif not h.base and LIB_DEADLINE >= need and rng.random() < 0.35:
                h.own = None
            else:
                h.own = clean_deadline(rng, worst)
            if rng.random() < 0.12:
                h.prod = clean_deadline(rng, worst)
            if rng.random() < 0.1:
                h.staging = rng.choice([1000, 2000])
            if h.calls():  # some handlers get a deadline close above their slowest call
                top_w, top = max((call_time(svc, c), n) for n, (_, c) in enumerate(h.calls()))
                top = h.calls()[top][1]
                alts = misreads(svc, top)
                if len(ties) < 2 and svc.name not in ties and float_exact(svc, top) and top_w >= 2000:
                    ties.add(svc.name)
                    h.planted = "tie"
                    set_deadline(rng, h, int(top_w))
                elif alts and rng.random() < 0.4:
                    d = pick_deadline(rng, top_w * Fraction(100, 99), min(top_w * Fraction(100, 85), max(alts.values())),
                                      FINE)
                    if d is not None:
                        h.planted = "near"
                        set_deadline(rng, h, d)
            svc.handlers.append(h)
        rng.shuffle(svc.handlers)


def spread_ranks(rng, svc):
    """Moves plain handlers' deadlines across each over-budget handler's, so its rank in the service is a fair draw."""
    for v in [h for h in svc.handlers if h.planted in VIOLATIONS]:
        dv = deadline(svc, v)
        ranked = [h for h in svc.handlers if h.calls()]
        target = rng.randrange(len(ranked))
        below = [h for h in ranked if deadline(svc, h) < dv]
        movable = [h for h in ranked if not h.planted]
        if len(below) > target:
            for h in rng.sample([h for h in below if h in movable], min(len(below) - target,
                                                                         len([h for h in below if h in movable]))):
                set_deadline(rng, h, pick_deadline(rng, dv, dv * Fraction(3, 2), (500, 100)))
        else:
            up = [h for h in ranked if h in movable and deadline(svc, h) >= dv
                  and max(call_time(svc, c) for _, c in h.calls()) * Fraction(100, 99) < dv]
            for h in rng.sample(up, min(target - len(below), len(up))):
                worst = max(call_time(svc, c) for _, c in h.calls())
                set_deadline(rng, h, pick_deadline(rng, max(worst * Fraction(100, 99), dv * Fraction(1, 2)), dv,
                                                   (500, 100, 50, 10)))


# ---- rendering --------------------------------------------------------------------------------------------------

def retry_yaml(s, ms):
    out = []
    names = {"timeout": "timeout", "backoff": "backoff", "max_backoff": "max_backoff"}
    for key in ("attempts", "timeout", "backoff", "multiplier", "max_backoff"):
        if key not in s:
            continue
        if key == "attempts":
            out.append(("attempts", str(s[key])))
        elif key == "multiplier":
            out.append(("backoff_multiplier", ms_text(Fraction(s[key]))))
        elif ms:
            out.append((f"{names[key]}_ms", str(s[key])))
        else:
            out.append((f"{names[key]}_seconds", seconds_text(s[key])))
    return out


def yaml_block(lines, indent, pairs):
    for k, v in pairs:
        lines.append(" " * indent + f"{k}: {v}")


def render_yaml(svc, rng, env):
    host = {"base": "internal", "production": "prod.internal", "staging": "staging.internal", "development": "localhost"}
    lines = []
    port = 8100 + [s[0] for s in SERVICES].index(svc.name)
    if env == "base":
        lines += [f"# {svc.name}: settings shared by every environment.",
                  "# The file for the environment in config/ is laid over this one when the service starts.",
                  f"service: {svc.name}", f"owner: team-{svc.team}", "log_level: info", "server:",
                  f"  port: {port}", f"  workers: {rng.choice([2, 4])}", f"  keepalive_seconds: {rng.choice([5, 15])}",
                  "database:", f"  url: postgresql://{svc.name}@db.internal/{svc.name}",
                  f"  pool_size: {rng.choice([5, 8, 10])}", f"  statement_timeout_ms: {rng.choice([3000, 5000, 8000])}",
                  "cache:", f"  ttl_seconds: {rng.choice([60, 300, 900])}", f"  max_entries: {rng.choice([1000, 5000])}"]
    elif env == "production":
        lines += [f"# Production settings for {svc.name}.", "log_level: warning", "server:",
                  f"  workers: {rng.choice([8, 16, 24])}", "database:",
                  f"  url: postgresql://{svc.name}@db-primary.prod.internal/{svc.name}",
                  f"  pool_size: {rng.choice([20, 30, 40])}"]
    elif env == "staging":
        lines += [f"# Staging settings for {svc.name}.", "log_level: info", "database:",
                  f"  url: postgresql://{svc.name}@db.staging.internal/{svc.name}"]
    else:
        lines += [f"# Settings for running {svc.name} on a laptop.", "log_level: debug", "server:", "  workers: 1",
                  "database:", f"  url: postgresql://{svc.name}@localhost/{svc.name}", "  pool_size: 2"]
    lines.append("clients:")
    for cname, c in svc.clients.items():
        lines.append(f"  {cname}:")
        if cname in EXTERNAL:
            url = EXTERNAL[cname] if env in ("base", "production") else EXTERNAL[cname].replace("https://",
                                                                                                "https://sandbox-")
        else:
            url = f"http://{cname}.{host[env]}:{8100 + [s[0] for s in SERVICES].index(cname)}"
        lines.append(f"    base_url: {url}")
        layer = {"base": c.base, "production": c.prod, "staging": c.staging, "development": c.dev}[env]
        if env == "base" and rng.random() < 0.3:
            lines.append(f"    pool_size: {rng.choice([4, 8, 16])}")
        yaml_block(lines, 4, retry_yaml(layer, svc.ms_config))
        ops = [(o.name, {"base": o.base, "production": o.prod, "staging": o.staging, "development": {}}[env])
               for o in c.ops]
        ops = [(n, s) for n, s in ops if s]
        if ops:
            lines.append("    operations:")
            for n, s in ops:
                lines.append(f"      {n}:")
                yaml_block(lines, 8, retry_yaml(s, svc.ms_config))
    handler_layer = [(h.cls, {"production": h.prod, "staging": h.staging}.get(env)) for h in svc.handlers]
    handler_layer = [(n, v) for n, v in handler_layer if v is not None]
    if handler_layer:
        lines.append("handlers:")
        for n, v in sorted(handler_layer):
            lines.append(f"  {n}:")
            lines.append(f"    deadline_ms: {v}" if svc.ms_config else f"    deadline_seconds: {seconds_text(v)}")
    if env == "base":
        lines += ["features:"] + [f"  {f}: {str(rng.random() < 0.5).lower()}" for f in
                                  rng.sample(["audit_log", "bulk_import", "dark_launch", "strict_validation",
                                              "webhooks", "rate_limits", "read_replicas", "soft_delete"], 4)]
    return "\n".join(lines) + "\n"


def field_type(f):
    return "int" if f in INT_FIELDS else "bool" if f in BOOL_FIELDS else "str"


def field_default(f):
    return {"int": "0", "bool": "False", "str": '""'}[field_type(f)]


def result_var(op, entity):
    word = op.split("_")[-1]
    return f"{op}_reply" if word in SHADOW or word == entity or word in ("self", "body", "item", "for") else word


def payload(entity, fields, rng, extra=""):
    keys = [fields[0]] + rng.sample(fields[1:-1], rng.randint(0, 1))
    parts = [f'"{k}": {entity}.{k}' for k in keys]
    if extra:
        parts.append(extra)
    return "{" + ", ".join(parts) + "}"


def call_lines(rng, h, call, entity, fields, attr):
    var = result_var(call.op, entity)
    target = f"self.{attr}.{call.op}"
    idf = fields[0]
    if call.mode == "loop":
        return ['for item in body.get("items", []):',
                f'    self.{attr}.{call.op}({{"{idf}": {entity}.{idf}, "item": item}})']
    if call.mode == "retry":
        args = []
        if "attempts" in call.retry:
            args.append(f"attempts={call.retry['attempts']}")
        if "pause" in call.retry:
            args.append(f"pause_seconds={seconds_text(call.retry['pause'])}")
        tail = "".join(", " + a for a in args)
        out = [f"{var} = retry_call({target}, {payload(entity, fields, rng)}{tail})"]
    elif rng.random() < 0.2:
        cond = rng.choice([f'{entity}.status != "closed"', f'body.get("dry_run") is not True',
                           f'{entity}.{fields[1]}'])
        return [f"if {cond}:", f"    {var} = {target}({payload(entity, fields, rng)})",
                f'    self.log.debug("{call.op} answered for %s", {entity}.{idf})']
    else:
        out = [f"{var} = {target}({payload(entity, fields, rng)})"]
    follow = rng.choice([
        [f"if not {var}:", f'    raise NotFound("no {call.op.replace("_", " ")} for %s" % {entity}.{idf})'],
        [f'{entity}.status = {var}.get("status", {entity}.status)'],
        [f'self.log.info("{call.op} for %s: %s", {entity}.{idf}, {var}.get("status"))'],
        [f'if {var}.get("error"):', f'    raise Conflict({var}["error"])'],
        [],
    ])
    return out + follow


def filler_pool(rng, entity, fields, verb):
    f = rng.choice(fields[1:-1])
    ints = [x for x in fields if field_type(x) == "int"]
    pool = [
        [f'if {entity}.status == "closed":', f'    raise Conflict("{entity} %s is closed" % {entity}.{fields[0]})'],
        [f'self.log.debug("{verb} {entity} %s, {f}=%s", {entity}.{fields[0]}, {entity}.{f})'],
        [f'if not {entity}.{f}:', f'    raise BadRequest("{f} is required")'] if field_type(f) != "bool" else
        [f'{entity}.{f} = bool({entity}.{f})'],
        [f'{entity}.updated_at = self.now()'],
        [f'publish(self.ctx, "{entity}.{verb}", {entity}.to_dict())'],
        [f'if {entity}.is_final():', f'    self.log.info("%s is final, leaving it as it is", {entity}.label())'],
        ['self.store.save(' + entity + ')'],
        [f'previous = self.store.get({entity}.{fields[0]})',
         f'if previous is not None and previous.status != {entity}.status:',
         f'    self.log.info("%s moves from %s to %s", {entity}.label(), previous.status, {entity}.status)'],
    ]
    if ints:
        pool.append([f'{entity}.{ints[0]} = max(0, {entity}.{ints[0]})'])
    rng.shuffle(pool)
    return pool


def render_handler(svc, h, rng):
    entity, fields = h.entity, svc.entities[h.entity]
    E = camel(entity)
    verb = next(v for v in VERBS if v[0] == h.verb)
    route = f"{verb[1]} /{plural(entity)}{verb[2].replace('{id}', '{' + fields[0] + '}')}"
    uses_retry = any(c.mode == "retry" for _, c in h.calls())
    what = verb[4].format(e=("an " if entity[0] in "aeiou" else "a ") + entity, n=entity, ep=plural(entity))
    lines = [f'"""{route}: {what}."""']
    if uses_retry:
        lines.append("from retrying.helpers import retry_call")
    lines.append("from service_base import BadRequest, Conflict, NotFound" + ("" if h.base else ", Handler"))
    lines.append("")
    if h.base:
        lines.append(f"from .base import {svc.base_cls}")
    for cname in sorted(h.attrs):
        lines.append(f"from ..clients.{cname} import {camel(cname)}Client")
    lines.append("from ..events import publish")
    lines.append(f"from ..models import {E}")
    lines.append(f"from ..store import {E}Store")
    lines.append(f"from ..validation import require_fields, validate_{entity}")
    lines += ["", "", f"class {h.cls}({svc.base_cls if h.base else 'Handler'}):", f'    route = "{route}"']
    if h.own is not None:
        lines.append(f"    deadline_ms = {h.own}" if svc.ms_deadline else f"    deadline_seconds = {seconds_text(h.own)}")
    lines += ["", "    def __init__(self, ctx):", "        super().__init__(ctx)",
              f"        self.store = {E}Store(ctx.database)"]
    for cname in sorted(h.attrs, key=lambda c: h.attrs[c]):
        lines.append(f"        self.{h.attrs[cname]} = {camel(cname)}Client(ctx)")
    pool = filler_pool(rng, entity, fields, h.verb)
    for m, calls in h.methods.items():
        lines.append("")
        body = []
        if m == "handle":
            lines.append("    def handle(self, request):")
            if verb[3]:
                body += ['body = dict(request.query)', f'body.setdefault("{fields[0]}", "")',
                         f"{entity} = {E}.from_dict(body)"]
            elif verb[0] == "create":
                body += [f'body = require_fields(request.json, ("{fields[0]}", "{fields[1]}"))',
                         f"validate_{entity}(body)", f"{entity} = {E}.from_dict(body)"]
            else:
                body += [f'body = dict(request.json or {{}}, {fields[0]}=request.params["{fields[0]}"])',
                         f"{entity} = {E}.from_dict(body)"]
        else:
            lines.append(f"    def {m}(self, {entity}, body):")
        steps = [call_lines(rng, h, c, entity, fields, h.attrs[c.client]) for c in calls]
        for _ in range(min(len(pool), rng.randint(2, 4))):
            steps.insert(rng.randint(0, len(steps)), pool.pop())
        for s in steps:
            body += s
        if m == "handle":
            for helper in [x for x in h.methods if x != "handle"]:
                body.append(f"self.{helper}({entity}, body)")
            code = {"create": 201, "cancel": 202, "export": 202}.get(verb[0], 200)
            body.append(f"return self.respond({code}, {entity}.to_dict())")
        elif rng.random() < 0.5:
            body.append(f"return {entity}")
        lines += ["        " + b for b in body]
    return "\n".join(lines) + "\n"


def render_client(svc, c, rng):
    E = camel(c.name)
    what = "the " + c.name.replace("_", " ") + (" provider" if c.name in EXTERNAL else " service")
    lines = [f'"""Calls to {what}."""', "from retrying import Client, TransientError, UpstreamUnavailable"
             if any(o.tries > 1 for o in c.ops) else "from retrying import Client", "", "", f"class {E}Client(Client):",
             f'    name = "{c.name}"']
    for op in c.ops:
        args = ""
        if "attempts" in op.pinned:
            args += f", attempts={op.pinned['attempts']}"
        if "timeout" in op.pinned:
            args += f", timeout_seconds={seconds_text(op.pinned['timeout'])}"
        lines += ["", f"    def {op.name}(self, payload):"]
        if op.tries > 1:
            lines += [f"        for _ in range({op.tries}):", "            try:",
                      f'                return self._call("{op.name}", payload{args})',
                      "            except (TransientError, UpstreamUnavailable):",
                      f'                self.log.warning("{op.name} failed, trying again")',
                      f'        raise self.unavailable("{op.name}")']
        elif rng.random() < 0.3:
            lines += [f'        reply = self._call("{op.name}", payload{args})',
                      '        return reply.get("data", reply)']
        else:
            lines += [f'        return self._call("{op.name}", payload{args})']
    return "\n".join(lines) + "\n"


def render_models(svc, rng):
    lines = [f'"""The records the {svc.name} service keeps and returns."""', "from dataclasses import asdict, dataclass",
             "", ""]
    for entity, fields in svc.entities.items():
        E = camel(entity)
        statuses = rng.sample(["pending", "open", "active", "held", "closed", "failed", "settled", "archived"], 4)
        lines += [f"{entity.upper()}_STATUSES = ({', '.join(repr(s) for s in sorted(statuses))})", "", "",
                  "@dataclass", f"class {E}:"]
        lines.append(f"    {fields[0]}: str")
        for f in fields[1:]:
            default = f'"{sorted(statuses)[0]}"' if f == "status" else field_default(f)
            lines.append(f"    {f}: {field_type(f)} = {default}")
        lines.append('    updated_at: str = ""')
        lines += ["", "    @classmethod", "    def from_dict(cls, data):",
                  "        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}",
                  "        return cls(**known)", "", "    def to_dict(self):", "        return asdict(self)", "",
                  "    def is_final(self):", f'        return self.status in ("closed", "archived", "failed")']
        ints = [f for f in fields if field_type(f) == "int"]
        if ints:
            f = ints[0]
            lines += ["", f"    def with_{f}(self, value):", "        if value < 0:",
                      f'            raise ValueError("{f} can\'t be negative")',
                      f"        return {E}(**dict(self.to_dict(), {f}=value))"]
        lines += ["", f"    def label(self):", f'        return f"{entity} {{self.{fields[0]}}} ({{self.status}})"', "", ""]
    return "\n".join(lines).rstrip() + "\n"


def render_validation(svc, rng):
    lines = [f'"""Checks on request bodies for {svc.name}."""', "import re", "", "from service_base import BadRequest",
             "", 'EMAIL = re.compile(r"^[^@\\s]+@[^@\\s]+\\.[a-z]{2,}$")', 'ID = re.compile(r"^[a-z0-9][a-z0-9_-]{2,63}$")',
             "", "", "def require_fields(data, names):", "    if not isinstance(data, dict):",
             '        raise BadRequest("the body must be a JSON object")',
             "    missing = [n for n in names if data.get(n) in (None, \"\")]", "    if missing:",
             '        raise BadRequest("missing: " + ", ".join(missing))', "    return data", "", "",
             "def require_positive(value, name):", "    if not isinstance(value, int) or value <= 0:",
             '        raise BadRequest(f"{name} must be a positive whole number")', "    return value", "", "",
             "def require_one_of(value, allowed, name):", "    if value not in allowed:",
             '        raise BadRequest(f"{name} must be one of {\', \'.join(sorted(allowed))}")', "    return value", ""]
    for entity, fields in svc.entities.items():
        lines += ["", f"def validate_{entity}(data):", f'    if not ID.match(str(data.get("{fields[0]}", ""))):',
                  f'        raise BadRequest("{fields[0]} is not a valid id")']
        for f in fields[1:-1]:
            t = field_type(f)
            if t == "int":
                lines += [f'    if "{f}" in data:', f'        require_positive(data["{f}"], "{f}")']
            elif "email" in f or f == "recipient":
                lines += [f'    if "{f}" in data and not EMAIL.match(data["{f}"]):',
                          f'        raise BadRequest("{f} is not an email address")']
            elif f in ("currency", "country", "locale"):
                n = {"currency": 3, "country": 2, "locale": 5}[f]
                lines += [f'    if "{f}" in data and len(str(data["{f}"])) != {n}:',
                          f'        raise BadRequest("{f} must be {n} characters")']
            elif t == "str":
                lines += [f'    if len(str(data.get("{f}", ""))) > {rng.choice([64, 128, 255])}:',
                          f'        raise BadRequest("{f} is too long")']
        lines += ["    return data", ""]
    return "\n".join(lines).rstrip() + "\n"


def render_serializers(svc, rng):
    lines = [f'"""How {svc.name} shapes what it returns."""', "", "", "def page(items, number, size=50):",
             "    if number < 1 or size < 1:", '        raise ValueError("page and size start at 1")',
             "    start = (number - 1) * size",
             '    return {"items": items[start:start + size], "page": number, "pages": max(1, -(-len(items) // size))}',
             "", "", "def money(cents, currency):", '    sign = "-" if cents < 0 else ""',
             '    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d} {currency}"', ""]
    for entity, fields in svc.entities.items():
        shown = fields[:3] + ["status"]
        lines += ["", f"def {entity}_summary({entity}):", "    return {"]
        lines += [f'        "{f}": {entity}.{f},' for f in dict.fromkeys(shown)]
        lines += ["    }", "", "", f"def {plural(entity)}_csv(rows):", f'    header = "{",".join(fields)}"',
                  "    out = [header]", "    for row in rows:",
                  "        out.append(\",\".join(str(getattr(row, f)) for f in header.split(\",\")))",
                  '    return "\\n".join(out) + "\\n"', ""]
    return "\n".join(lines).rstrip() + "\n"


def render_store(svc, rng):
    lines = [f'"""Reads and writes the {svc.name} tables."""', "from contextlib import closing", "",
             f"from .models import {', '.join(camel(e) for e in svc.entities)}", ""]
    for entity, fields in svc.entities.items():
        E, table = camel(entity), plural(entity)
        cols = fields + ["updated_at"]
        col_text = ", ".join(cols)
        marks = ", ".join(["%s"] * len(cols))
        updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols[1:])
        lines += ["", f"class {E}Store:", f'    table = "{table}"', f"    columns = {tuple(cols)!r}", "",
                  "    def __init__(self, db):", "        self.db = db", "",
                  f"    def get(self, {fields[0]}):", "        with closing(self.db.cursor()) as cur:",
                  f'            cur.execute("SELECT {col_text} FROM {table} WHERE {fields[0]} = %s", ({fields[0]},))',
                  "            row = cur.fetchone()",
                  f"        return {E}(**dict(zip(self.columns, row))) if row else None", "",
                  f"    def list_by_status(self, status, limit={rng.choice([50, 100, 500])}):",
                  "        with closing(self.db.cursor()) as cur:",
                  f'            cur.execute("SELECT {col_text} FROM {table} WHERE status = %s ORDER BY {fields[0]} LIMIT %s",',
                  "                        (status, limit))",
                  f"            return [{E}(**dict(zip(self.columns, row))) for row in cur.fetchall()]", "",
                  f"    def save(self, {entity}):", f"        values = tuple(getattr({entity}, c) for c in self.columns)",
                  "        with closing(self.db.cursor()) as cur:",
                  f'            cur.execute("INSERT INTO {table} ({col_text}) VALUES ({marks}) "',
                  f'                        "ON CONFLICT ({fields[0]}) DO UPDATE SET {updates}", values)',
                  "        self.db.commit()", f"        return {entity}", "",
                  f"    def delete(self, {fields[0]}):", "        with closing(self.db.cursor()) as cur:",
                  f'            cur.execute("DELETE FROM {table} WHERE {fields[0]} = %s", ({fields[0]},))',
                  "            deleted = cur.rowcount", "        self.db.commit()", "        return deleted == 1", "",
                  "    def count_by_status(self):", "        with closing(self.db.cursor()) as cur:",
                  f'            cur.execute("SELECT status, COUNT(*) FROM {table} GROUP BY status")',
                  "            return dict(cur.fetchall())", ""]
    return "\n".join(lines).rstrip() + "\n"


def render_events(svc, rng):
    kinds = [f"{e}.{v[0]}" for e in svc.entities for v in VERBS if v[0] in ("create", "update", "cancel", "sync",
                                                                             "approve")]
    return "\n".join([
        f'"""Events {svc.name} publishes after it changes a record."""', "import json", "import uuid", "",
        f'TOPIC = "{svc.name}.events"', "KINDS = (", *[f'    "{k}",' for k in kinds], ")", "", "",
        "def envelope(kind, data):", "    if kind not in KINDS:", '        raise ValueError(f"unknown event kind {kind}")',
        f'    return {{"id": str(uuid.uuid4()), "source": "{svc.name}", "kind": kind, "data": data}}', "", "",
        "def publish(ctx, kind, data):",
        '    """Queue the event on the outbox; the relay sends it after the request\'s transaction commits."""',
        "    ctx.outbox.append((TOPIC, json.dumps(envelope(kind, data), sort_keys=True)))", ""])


def render_job(svc, rng, entity, cname, op):
    E, fields = camel(entity), svc.entities[entity]
    attr = ALIASES[cname] if rng.random() < 0.5 else cname
    return "\n".join([
        f'"""Runs each night: brings every open {entity} in line with {cname.replace("_", " ")}."""',
        "from service_base import Job", "", f"from ..clients.{cname} import {camel(cname)}Client",
        f"from ..models import {E}", "", "", f"class Nightly{E}{camel(op)}Job(Job):",
        f'    schedule = "{rng.randint(0, 59)} {rng.randint(1, 5)} * * *"', "", "    def __init__(self, ctx):",
        "        super().__init__(ctx)", f"        self.{attr} = {camel(cname)}Client(ctx)", "", "    def run(self):",
        "        done = 0", f"        for row in self.pending():", f"            {entity} = {E}.from_dict(row)",
        f'            reply = self.{attr}.{op}({{"{fields[0]}": {entity}.{fields[0]}}})',
        '            if reply.get("status") == "failed":',
        f'                self.log.warning("{op} failed for %s", {entity}.{fields[0]})', "                continue",
        "            done += 1", f'        self.log.info("{op}: %d done", done)', "        return done", ""])


def render_tests(svc, rng):
    lines = ['"""Tests for the request handlers, with fake clients."""', "import unittest", "",
             "from service_base import BadRequest", "from service_base.testing import FakeContext, request", ""]
    chosen = [h for h in svc.handlers if h.verb == "create"]
    for h in chosen:
        lines.append(f"from {svc.name}.handlers.{h.module} import {h.cls}")
    for h in chosen:
        fields = svc.entities[h.entity]
        lines += ["", "", f"class {h.cls}Test(unittest.TestCase):", "    def setUp(self):",
                  "        self.ctx = FakeContext()"]
        for cname in sorted(h.attrs):
            lines.append(f'        self.ctx.fake_client("{cname}", default={{"status": "ok"}})')
        lines += [f"        self.handler = {h.cls}(self.ctx)", "", "    def test_an_empty_body_is_refused(self):",
                  "        with self.assertRaises(BadRequest):", "            self.handler.handle(request(json={}))", "",
                  f"    def test_a_body_without_{fields[1]}_is_refused(self):",
                  "        with self.assertRaises(BadRequest):",
                  f'            self.handler.handle(request(json={{"{fields[0]}": "{h.entity[:3]}_0001"}}))']
    lines += ["", "", 'if __name__ == "__main__":', "    unittest.main()"]
    return "\n".join(lines) + "\n"


def render_model_tests(svc):
    lines = ['"""Tests for the records."""', "import unittest", "",
             f"from {svc.name}.models import {', '.join(camel(e) for e in svc.entities)}", ""]
    for entity, fields in svc.entities.items():
        E = camel(entity)
        lines += ["", f"class {E}Test(unittest.TestCase):", "    def test_round_trip(self):",
                  f'        {entity} = {E}.from_dict({{"{fields[0]}": "{entity[:3]}_1", "unknown": 1}})',
                  f'        self.assertEqual({E}.from_dict({entity}.to_dict()), {entity})', "",
                  "    def test_a_new_record_is_not_final(self):",
                  f'        self.assertFalse({E}("{entity[:3]}_1").is_final())', ""]
    lines += ["", 'if __name__ == "__main__":', "    unittest.main()"]
    return "\n".join(lines) + "\n"


def render_base(svc):
    d = svc.base_deadline
    return "\n".join([
        f'"""The base of the {svc.name} handlers: shared parsing and paging."""', "from service_base import Handler",
        "", "from ..serializers import page", "", "", f"class {svc.base_cls}(Handler):",
        f"    deadline_ms = {d}" if svc.ms_deadline else f"    deadline_seconds = {seconds_text(d)}",
        "    page_size = 50", "", "    def paged(self, items, request):",
        '        number = int(request.query.get("page", 1))', "        return page(items, number, self.page_size)", "",
        "    def caller(self, request):", '        return request.headers.get("x-caller", "anonymous")', ""])


def render_service_readme(svc):
    lines = [f"# {svc.name}", "", f"Owned by team-{svc.team}. Settings are in `service.yaml`, with one file per "
             "environment in `config/` laid over it.", "", "## Routes", ""]
    for h in sorted(svc.handlers, key=lambda h: h.module):
        verb = next(v for v in VERBS if v[0] == h.verb)
        lines.append(f"- `{verb[1]} /{plural(h.entity)}{verb[2]}`: `{h.cls}` in `handlers/{h.module}.py`")
    lines += ["", "## Calls out to", ""] + [f"- `{c}`" for c in svc.clients]
    lines += ["", "## Running it", "", "```", f"APP_ENV=development python -m service_base.serve {svc.name}", "```", ""]
    return "\n".join(lines)


def render_runbook(svc, rng):
    deps = list(svc.clients)
    lines = [f"# {svc.name} runbook", "", f"On call: team-{svc.team}. Dashboards: `{svc.name} / requests`, "
             f"`{svc.name} / dependencies` and `{svc.name} / database`.", "", "## Alerts", ""]
    alerts = [
        ("5xx rate above 2% for 5 minutes", "Check the dependencies dashboard first. Most 5xx here come from a "
         "dependency that is down, not from this service's own code."),
        ("504 rate above 1% for 10 minutes", "A handler ran past its deadline. Look at which route, then at the "
         "slowest dependency that route calls. Raising a deadline needs the owning team's sign-off."),
        ("database pool exhausted", "Look for a long transaction in `pg_stat_activity`. The pool size is in "
         "`config/production.yaml`; raise it only together with the database's connection limit."),
        ("outbox lag above 2 minutes", "The relay is behind. Events are kept, so nothing is lost; restart the relay "
         "if it is stuck."),
        ("nightly job failed", "Jobs are safe to run again: each one picks up only the records still pending. "
         "Start it again from the scheduler once the cause is fixed."),
    ]
    for title, text in rng.sample(alerts, 4):
        lines += [f"### {title}", "", text, ""]
    lines += ["## Dependencies", ""]
    for d in deps:
        lines.append(f"- `{d}`: " + rng.choice([
            "calls fail fast when it is down; the dependencies dashboard shows its error rate.",
            "has a status page; check it before paging its team.",
            "its team is in the same on-call rotation as ours on weekends.",
            "rate limits us per host; a burst of 429s means a job is running at the wrong time.",
        ]))
    lines += ["", "## Deploying", "", "Deploys go out through the pipeline. Production runs with `APP_ENV=production`, "
              "so `config/production.yaml` is laid over `service.yaml`. A settings change is a deploy like any other: "
              "open a pull request, get a review from the owning team, and watch the dashboards for 15 minutes "
              "after it goes out.", "", "Roll back by deploying the previous build. Schema changes are made to work "
              "with the old and the new build, so a rollback never needs a migration of its own.", ""]
    return "\n".join(lines)


def render_init(svc):
    lines = [f'"""The {svc.name} service."""', "from service_base import App", ""]
    for h in sorted(svc.handlers, key=lambda h: h.module):
        lines.append(f"from .handlers.{h.module} import {h.cls}")
    lines += ["", f'VERSION = "1.{len(svc.handlers)}.0"', "", "", "def create_app(ctx):",
              f'    app = App("{svc.name}", ctx)']
    for h in sorted(svc.handlers, key=lambda h: h.module):
        lines.append(f"    app.add({h.cls})")
    lines += ["    return app", ""]
    return "\n".join(lines)


LIBS = {
    "libs/retrying/retrying/__init__.py": '''"""Clients for other services, with retries."""
from .client import Client
from .errors import TransientError, UpstreamUnavailable
from .policy import RetryPolicy

__all__ = ["Client", "RetryPolicy", "TransientError", "UpstreamUnavailable"]
''',
    "libs/retrying/retrying/errors.py": '''class TransientError(Exception):
    """A failure that may not happen again: a timeout, a refused connection, a 502, 503 or 504."""


class UpstreamUnavailable(Exception):
    """Every attempt at a call failed."""
''',
    "libs/retrying/retrying/policy.py": '''"""Retry settings for one operation of a client."""
from dataclasses import dataclass, replace

TIMES = ("timeout", "backoff", "max_backoff")


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 3
    timeout_seconds: float = 2.0
    backoff_seconds: float = 0.2
    backoff_multiplier: float = 2.0
    max_backoff_seconds: float = 2.0

    def backoff_before(self, attempt):
        """Seconds to wait before attempt number `attempt`; the first retry is attempt 2."""
        delay = self.backoff_seconds * self.backoff_multiplier ** (attempt - 2)
        return min(delay, self.max_backoff_seconds)

    def merged(self, layer):
        """This policy with the keys one settings layer sets laid over it; other keys are left alone."""
        changes = {}
        for key, value in layer.items():
            if key == "attempts":
                changes["attempts"] = int(value)
            elif key == "backoff_multiplier":
                changes[key] = float(value)
            elif key.endswith("_ms") and key[:-3] in TIMES:
                changes[key[:-3] + "_seconds"] = value / 1000
            elif key.endswith("_seconds") and key[:-8] in TIMES:
                changes[key] = float(value)
        if changes.get("attempts", self.attempts) < 1:
            raise ValueError("attempts must be at least 1")
        return replace(self, **changes)
''',
    "libs/retrying/retrying/client.py": '''"""The base of every client of another service."""
import time
from dataclasses import replace

from .errors import TransientError, UpstreamUnavailable
from .policy import RetryPolicy
from .transport import Transport


class Client:
    """Settings come from `clients.<name>` in the service's merged settings: the keys at that level apply to every
    operation, and `operations.<operation>` under it sets keys for one operation."""

    name = ""

    def __init__(self, ctx):
        self.ctx = ctx
        self.log = ctx.logger(f"client.{self.name}")
        self.settings = ctx.settings.get("clients", {}).get(self.name, {})
        self.transport = Transport(self.settings.get("base_url", f"http://{self.name}.internal"),
                                   pool_size=self.settings.get("pool_size", 4))

    def policy(self, operation):
        client_layer = {k: v for k, v in self.settings.items() if k != "operations"}
        operation_layer = self.settings.get("operations", {}).get(operation, {})
        return RetryPolicy().merged(client_layer).merged(operation_layer)

    def unavailable(self, operation):
        return UpstreamUnavailable(f"{self.name}.{operation}")

    def _call(self, operation, payload, attempts=None, timeout_seconds=None):
        policy = self.policy(operation)
        if attempts is not None:
            policy = replace(policy, attempts=attempts)
        if timeout_seconds is not None:
            policy = replace(policy, timeout_seconds=timeout_seconds)
        last = None
        for attempt in range(1, policy.attempts + 1):
            if attempt > 1:
                time.sleep(policy.backoff_before(attempt))
            try:
                return self.transport.post(operation, payload, timeout=policy.timeout_seconds)
            except TransientError as exc:
                self.log.info("%s.%s attempt %d of %d failed: %s", self.name, operation, attempt, policy.attempts, exc)
                last = exc
        raise self.unavailable(operation) from last
''',
    "libs/retrying/retrying/transport.py": '''"""JSON over HTTP, one request per call."""
import json
import socket
import urllib.error
import urllib.request

from .errors import TransientError

RETRYABLE = {502, 503, 504}


class Transport:
    def __init__(self, base_url, pool_size=4):
        self.base_url = base_url.rstrip("/")
        self.pool_size = pool_size

    def post(self, operation, payload, timeout):
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(f"{self.base_url}/{operation}", data=body, method="POST",
                                     headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            if exc.code in RETRYABLE:
                raise TransientError(f"HTTP {exc.code}") from exc
            raise
        except (urllib.error.URLError, socket.timeout, ConnectionError) as exc:
            raise TransientError(str(exc)) from exc
''',
    "libs/retrying/retrying/helpers.py": '''"""Retrying a whole call from the caller's side."""
import time

from .errors import TransientError, UpstreamUnavailable

DEFAULT_ATTEMPTS = 2


def retry_call(fn, *args, attempts=DEFAULT_ATTEMPTS, pause_seconds=0.5, **kwargs):
    """Call fn up to `attempts` times, sleeping `pause_seconds` between tries, while it fails with a transient error
    or runs out of its own attempts."""
    for attempt in range(1, attempts + 1):
        try:
            return fn(*args, **kwargs)
        except (TransientError, UpstreamUnavailable):
            if attempt == attempts:
                raise
            time.sleep(pause_seconds)
''',
    "libs/retrying/README.md": '''# retrying

`Client` is the base of every client of another service. A subclass sets `name`, which picks its settings from
`clients.<name>`, and makes each call with `self._call(operation, payload)`. `RetryPolicy` holds the defaults.

`retry_call` in `retrying.helpers` retries a whole call from the caller's side.
''',
    "libs/service_base/service_base/__init__.py": '''"""What every service is built on."""
from .app import App
from .errors import BadRequest, Conflict, NotFound
from .handler import Handler
from .job import Job

__all__ = ["App", "BadRequest", "Conflict", "Handler", "Job", "NotFound"]
''',
    "libs/service_base/service_base/errors.py": '''class HttpError(Exception):
    status = 500


class BadRequest(HttpError):
    status = 400


class NotFound(HttpError):
    status = 404


class Conflict(HttpError):
    status = 409
''',
    "libs/service_base/service_base/handler.py": '''"""The base of every request handler."""
import datetime
from dataclasses import dataclass


@dataclass
class Response:
    status: int
    body: dict


class Handler:
    """A request still running when its deadline passes is cancelled and answered with a 504."""

    route = ""
    deadline_seconds = 10

    def __init__(self, ctx):
        self.ctx = ctx
        self.log = ctx.logger(type(self).__name__)

    def deadline(self):
        """Seconds this handler may take: `handlers.<class name>` in the merged settings first, then the class."""
        override = self.ctx.settings.get("handlers", {}).get(type(self).__name__, {})
        if "deadline_ms" in override:
            return override["deadline_ms"] / 1000
        if "deadline_seconds" in override:
            return override["deadline_seconds"]
        for klass in type(self).__mro__:
            if "deadline_ms" in vars(klass):
                return klass.deadline_ms / 1000
            if "deadline_seconds" in vars(klass):
                return klass.deadline_seconds
        raise AssertionError("Handler sets deadline_seconds")

    def now(self):
        return datetime.datetime.now(datetime.timezone.utc).isoformat()

    def respond(self, status, body):
        return Response(status, body)

    def handle(self, request):
        raise NotImplementedError
''',
    "libs/service_base/service_base/job.py": '''"""The base of every scheduled job. Jobs run outside any request and have no deadline."""


class Job:
    schedule = ""

    def __init__(self, ctx):
        self.ctx = ctx
        self.log = ctx.logger(type(self).__name__)

    def pending(self):
        return self.ctx.queue(type(self).__name__).drain()

    def run(self):
        raise NotImplementedError
''',
    "libs/service_base/service_base/app.py": '''"""Routes requests to handlers and holds each one to its deadline."""
import concurrent.futures

from .errors import HttpError
from .handler import Response


class App:
    def __init__(self, name, ctx):
        self.name = name
        self.ctx = ctx
        self.routes = {}
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=ctx.settings.get("server", {}).get("workers", 4))

    def add(self, handler_class):
        self.routes[handler_class.route] = handler_class(self.ctx)

    def dispatch(self, route, request):
        handler = self.routes.get(route)
        if handler is None:
            return Response(404, {"error": "no such route"})
        future = self.pool.submit(handler.handle, request)
        try:
            return future.result(timeout=handler.deadline())
        except concurrent.futures.TimeoutError:
            future.cancel()
            return Response(504, {"error": "deadline passed"})
        except HttpError as exc:
            return Response(exc.status, {"error": str(exc)})
''',
    "libs/service_base/service_base/context.py": '''"""What a running service hands its handlers, jobs and clients."""
import logging
import os
from pathlib import Path

from config import load


class Context:
    def __init__(self, service_dir, env=None):
        self.env = env or os.environ.get("APP_ENV", "development")
        self.settings = load(Path(service_dir), self.env)
        self.outbox = []

    @property
    def database(self):
        raise NotImplementedError("the database connection is wired up by the deployment")

    def logger(self, name):
        return logging.getLogger(f"{self.settings.get('service', 'service')}.{name}")

    def queue(self, name):
        raise NotImplementedError("queues are wired up by the deployment")
''',
    "libs/service_base/service_base/testing.py": '''"""Fakes for handler tests."""
import logging
from types import SimpleNamespace


class FakeContext:
    def __init__(self, settings=None):
        self.settings = settings or {}
        self.fakes = {}

    def logger(self, name):
        return logging.getLogger(name)

    def fake_client(self, name, default=None):
        self.fakes[name] = default or {}


def request(json=None, params=None, query=None, headers=None):
    return SimpleNamespace(json=json, params=params or {}, query=query or {}, headers=headers or {})
''',
    "libs/service_base/service_base/serve.py": '''"""python -m service_base.serve <service>: serve one service on its configured port."""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from .context import Context


def main(name):
    service_dir = Path(__file__).resolve().parents[3] / "services" / name
    sys.path.append(str(service_dir))
    ctx = Context(service_dir)
    app = __import__(name).create_app(ctx)

    class Serve(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers.get("content-length", 0))
            body = json.loads(self.rfile.read(size) or b"{}")
            resp = app.dispatch(f"POST {self.path}", SimpleNamespace(json=body, params={}, query={},
                                                                    headers=dict(self.headers)))
            self.send_response(resp.status)
            self.end_headers()
            self.wfile.write(json.dumps(resp.body).encode("utf-8"))

    port = ctx.settings.get("server", {}).get("port", 8000)
    ThreadingHTTPServer(("127.0.0.1", port), Serve).serve_forever()


if __name__ == "__main__":
    main(sys.argv[1])
''',
    "libs/config/config/__init__.py": '''"""Service settings: service.yaml with the environment's file laid over it."""
from .loader import deep_merge, load

__all__ = ["deep_merge", "load"]
''',
    "libs/config/config/loader.py": '''from pathlib import Path

from .yaml_lite import parse


def deep_merge(base, overlay):
    """overlay laid over base: a mapping in both is merged key by key, anything else in overlay replaces base's."""
    out = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load(service_dir, env):
    """service.yaml, then config/<env>.yaml laid over it. Production runs with APP_ENV=production."""
    service_dir = Path(service_dir)
    settings = parse((service_dir / "service.yaml").read_text(encoding="utf-8"))
    overlay = service_dir / "config" / f"{env}.yaml"
    if overlay.is_file():
        settings = deep_merge(settings, parse(overlay.read_text(encoding="utf-8")))
    return settings
''',
    "libs/config/config/yaml_lite.py": '''"""The part of YAML our settings files use: nested mappings, two spaces a level, scalars, # comments."""


def scalar(text):
    if text in ("true", "false"):
        return text == "true"
    for kind in (int, float):
        try:
            return kind(text)
        except ValueError:
            pass
    return text.strip('"')


def parse(text):
    root = {}
    stack = [(-1, root)]
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, sep, value = line.strip().partition(":")
        if not sep:
            raise ValueError(f"line {number}: expected key: value")
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if value.strip():
            parent[key] = scalar(value.strip())
        else:
            parent[key] = {}
            stack.append((indent, parent[key]))
    return root
''',
}

README = """# Storefront services

Twenty-four small services behind the storefront, one folder each under `services/`, and the libraries they share
under `libs/`.

- `libs/service_base`: the request handler and job base classes, the app that routes requests and holds each handler to
  its deadline, and test fakes.
- `libs/retrying`: the base class of every client of another service, its retry settings and a helper that retries a
  whole call.
- `libs/config`: loads `service.yaml` and lays the environment's file from `config/` over it.

Each service has `service.yaml`, `config/development.yaml`, `config/staging.yaml` and `config/production.yaml`, its
package (handlers, clients, jobs, models) and its tests. Production runs every service with `APP_ENV=production`.

Run one service: `PYTHONPATH=libs/service_base:libs/retrying:libs/config APP_ENV=development python -m
service_base.serve <service>`.

[RETRY_BUDGETS.md](RETRY_BUDGETS.md) says how long a call to another service can take and which deadline it must fit
in.
"""

RULES = """# Retry budgets

Every request handler has a deadline. When it passes, the request is cancelled and the caller gets a 504. A call to
another service that keeps retrying can use up the whole deadline by itself. This note says how to work out, from the
code and settings alone, the longest one outbound call can take in production, and which deadline it has to fit in.

## Call sites

An outbound call site is a call to an operation of a service client, written in a method of a request handler class.

- A request handler class derives from `service_base.Handler`, directly or through a service's own base class. Jobs
  (classes deriving from `service_base.Job`), tests and module-level functions are not request handlers, even when they
  call the same clients.
- A service client derives from `retrying.Client`, and its operations are its public methods. A handler creates its
  clients in `__init__` and keeps each in an attribute. A call is written `self.<attribute>.<operation>(...)`, or
  `retry_call(self.<attribute>.<operation>, ...)` with `retry_call` from `retrying.helpers`, which is also a call site
  of that operation.
- A call site is named by four values:
  - `service`: the service's folder under `services/`, such as `billing`.
  - `file`: the path of the handler's file from the repository root, with `/` between folders, such as
    `services/billing/billing/handlers/create_charge.py`. Each handler file holds one handler class.
  - `function`: the name of the method the call is written in, without the class name, such as `handle`.
  - `callee`: the client's `name` attribute, a dot, and the operation, such as `ledger.post_entry`. The attribute the
    handler keeps the client in can have another name.
- Calls with the same four values are one entry.

## The settings of an operation in production

A service's settings are its `service.yaml` with `config/production.yaml` laid over it: a mapping in both files is
merged key by key, and any other value in `production.yaml` replaces the one in `service.yaml`. `config/staging.yaml`
and `config/development.yaml` never apply in production.

An operation's retry settings start from the defaults in `RetryPolicy`, in `libs/retrying/retrying/policy.py`. Then the
keys set directly under `clients.<name>` in the merged settings replace those defaults, and then the keys under
`clients.<name>.operations.<operation>` replace those. So a key set for one operation in `service.yaml` wins over the
same key set for the whole client in `production.yaml`.

The keys are `attempts`, `timeout_seconds` or `timeout_ms`, `backoff_seconds` or `backoff_ms`, `backoff_multiplier`,
and `max_backoff_seconds` or `max_backoff_ms`. Each service writes every time in its settings files in one unit. Other
keys, such as `base_url` or `pool_size`, don't change how long a call takes.

When an operation's code passes `attempts=` or `timeout_seconds=` to `self._call`, that value replaces the one from the
settings.

## The longest one call can take

One `self._call` with `a` attempts, timeout `t`, backoff `b`, multiplier `m` and largest backoff `c` takes at most

    a * t + (the sum, for k from 1 to a - 1, of min(b * m ** (k - 1), c))

Every attempt runs to its timeout, and the client waits the backoff before each attempt after the first.

- An operation whose code makes its `self._call` again after an error, in a loop of `range(n)`, takes at most `n` times
  the time of one `self._call`.
- `retry_call(fn, ...)` calls `fn` up to `attempts` times and sleeps `pause_seconds` between tries, so it takes at
  most `attempts * (the time of fn) + (attempts - 1) * pause_seconds`. An argument the call leaves out takes the
  default in the signature of `retry_call`.
- A call inside a loop over items, such as `for item in body.get("items", []):`, is judged as one call. That loop is
  not a retry.
- Nothing else counts: no network time, no time spent in the handler's own code, no other call the handler makes.

## The deadline of a handler

The first of these that is set:

1. `handlers.<class name>.deadline_seconds` or `deadline_ms` in the merged settings.
2. `deadline_seconds` or `deadline_ms` set in the handler class itself, or else in the nearest class it derives from.
3. `deadline_seconds` of `service_base.Handler`, in `libs/service_base/service_base/handler.py`.

## Over budget

A call site is over budget when the longest its call can take is greater than its handler's deadline. A time equal to
the deadline is within it. Don't round anywhere.
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def render(services, rng, repo):
    write(repo / "README.md", README)
    write(repo / "RETRY_BUDGETS.md", RULES)
    for rel, text in LIBS.items():
        write(repo / rel, text)
    for svc in services:
        root = repo / "services" / svc.name
        pkg = root / svc.name
        write(root / "README.md", render_service_readme(svc))
        write(root / "docs" / "runbook.md", render_runbook(svc, rng))
        write(root / "service.yaml", render_yaml(svc, rng, "base"))
        for env in ("production", "staging", "development"):
            write(root / "config" / f"{env}.yaml", render_yaml(svc, rng, env))
        write(pkg / "__init__.py", render_init(svc))
        write(pkg / "models.py", render_models(svc, rng))
        write(pkg / "validation.py", render_validation(svc, rng))
        write(pkg / "serializers.py", render_serializers(svc, rng))
        write(pkg / "clients" / "__init__.py", "")
        for c in svc.clients.values():
            write(pkg / "clients" / f"{c.name}.py", render_client(svc, c, rng))
        write(pkg / "handlers" / "__init__.py", "")
        if any(h.base for h in svc.handlers):
            write(pkg / "handlers" / "base.py", render_base(svc))
        for h in svc.handlers:
            write(pkg / "handlers" / f"{h.module}.py", render_handler(svc, h, rng))
        write(pkg / "store.py", render_store(svc, rng))
        write(pkg / "events.py", render_events(svc, rng))
        write(pkg / "jobs" / "__init__.py", "")
        for cname, c in svc.clients.items():
            entity = rng.choice(list(svc.entities))
            write(pkg / "jobs" / f"nightly_{cname}.py", render_job(svc, rng, entity, cname, rng.choice(c.ops).name))
        write(root / "tests" / "test_handlers.py", render_tests(svc, rng))
        write(root / "tests" / "test_models.py", render_model_tests(svc))


# ---- a second reader: the written files only, by the rules in RETRY_BUDGETS.md ----------------------------------

def read_yaml(path):
    root, stack = {}, [(-1, {})]
    stack = [(-1, root)]
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, _, value = line.strip().partition(":")
        while stack[-1][0] >= indent:
            stack.pop()
        if value.strip():
            stack[-1][1][key] = value.strip()
        else:
            stack[-1][1][key] = {}
            stack.append((indent, stack[-1][1][key]))
    return root


def merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def ms_of(key, text):
    return Fraction(text) if key.endswith("_ms") else Fraction(text) * 1000


def layer_into(policy, layer):
    for key, value in layer.items():
        if key == "attempts":
            policy["attempts"] = int(value)
        elif key == "backoff_multiplier":
            policy["multiplier"] = Fraction(value)
        else:
            for name in ("max_backoff", "timeout", "backoff"):
                if key in (f"{name}_ms", f"{name}_seconds"):
                    policy[name] = ms_of(key, value)
                    break


def const(node, env):
    if isinstance(node, ast.Constant):
        return node.value
    return env[node.id]


def read_back(repo):
    policy_src = ast.parse((repo / "libs/retrying/retrying/policy.py").read_text(encoding="utf-8"))
    cls = next(n for n in policy_src.body if isinstance(n, ast.ClassDef) and n.name == "RetryPolicy")
    raw = {n.target.id: n.value.value for n in cls.body if isinstance(n, ast.AnnAssign)}
    defaults = {"attempts": raw["attempts"], "timeout": Fraction(str(raw["timeout_seconds"])) * 1000,
                "backoff": Fraction(str(raw["backoff_seconds"])) * 1000,
                "multiplier": Fraction(str(raw["backoff_multiplier"])),
                "max_backoff": Fraction(str(raw["max_backoff_seconds"])) * 1000}
    helpers = ast.parse((repo / "libs/retrying/retrying/helpers.py").read_text(encoding="utf-8"))
    env = {n.targets[0].id: n.value.value for n in helpers.body if isinstance(n, ast.Assign)}
    fn = next(n for n in helpers.body if isinstance(n, ast.FunctionDef) and n.name == "retry_call")
    helper_defaults = {a.arg: const(d, env) for a, d in zip(fn.args.kwonlyargs, fn.args.kw_defaults)}
    handler_src = ast.parse((repo / "libs/service_base/service_base/handler.py").read_text(encoding="utf-8"))
    hcls = next(n for n in handler_src.body if isinstance(n, ast.ClassDef) and n.name == "Handler")
    lib_deadline = next(Fraction(str(n.value.value)) * 1000 for n in hcls.body if isinstance(n, ast.Assign)
                        and n.targets[0].id == "deadline_seconds")

    def class_deadline(node):
        for n in node.body:
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
                if n.targets[0].id == "deadline_ms":
                    return Fraction(str(n.value.value))
                if n.targets[0].id == "deadline_seconds":
                    return Fraction(str(n.value.value)) * 1000
        return None

    found = []
    for root in sorted((repo / "services").iterdir()):
        name = root.name
        settings = merge(read_yaml(root / "service.yaml"), read_yaml(root / "config" / "production.yaml"))
        pkg = root / name
        clients = {}
        for path in sorted((pkg / "clients").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in tree.body:
                if isinstance(node, ast.ClassDef) and any(getattr(b, "id", "") == "Client" for b in node.bases):
                    cname = next(n.value.value for n in node.body if isinstance(n, ast.Assign)
                                 and n.targets[0].id == "name")
                    ops = {}
                    for fdef in node.body:
                        if not isinstance(fdef, ast.FunctionDef) or fdef.name.startswith("_"):
                            continue
                        tries = 1
                        for loop in ast.walk(fdef):
                            if isinstance(loop, ast.For) and isinstance(loop.iter, ast.Call) \
                                    and getattr(loop.iter.func, "id", "") == "range":
                                tries = loop.iter.args[0].value
                        call = next(c for c in ast.walk(fdef) if isinstance(c, ast.Call)
                                    and getattr(c.func, "attr", "") == "_call")
                        op = call.args[0].value
                        kw = {k.arg: k.value.value for k in call.keywords}
                        layers = settings["clients"][cname]
                        policy = dict(defaults)
                        layer_into(policy, {k: v for k, v in layers.items() if k != "operations"})
                        layer_into(policy, layers.get("operations", {}).get(op, {}))
                        if "attempts" in kw:
                            policy["attempts"] = kw["attempts"]
                        if "timeout_seconds" in kw:
                            policy["timeout"] = Fraction(str(kw["timeout_seconds"])) * 1000
                        a = policy["attempts"]
                        one = a * policy["timeout"] + sum(min(policy["backoff"] * policy["multiplier"] ** (k - 1),
                                                              policy["max_backoff"]) for k in range(1, a))
                        ops[fdef.name] = tries * one
                    clients[node.name] = (cname, ops)
        bases = {}
        if (pkg / "handlers" / "base.py").is_file():
            for node in ast.parse((pkg / "handlers" / "base.py").read_text(encoding="utf-8")).body:
                if isinstance(node, ast.ClassDef):
                    bases[node.name] = class_deadline(node)
        for path in sorted((pkg / "handlers").glob("*.py")):
            if path.name in ("__init__.py", "base.py"):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
            assert len(classes) == 1, path
            node = classes[0]
            base = node.bases[0].id
            d = class_deadline(node)
            if d is None:
                d = bases[base] if base in bases else lib_deadline
            over = settings.get("handlers", {}).get(node.name, {})
            if "deadline_ms" in over:
                d = Fraction(over["deadline_ms"])
            elif "deadline_seconds" in over:
                d = Fraction(over["deadline_seconds"]) * 1000
            init = next(f for f in node.body if isinstance(f, ast.FunctionDef) and f.name == "__init__")
            attrs = {}
            for st in init.body:
                if isinstance(st, ast.Assign) and isinstance(st.value, ast.Call) and st.value.func.id in clients:
                    attrs[st.targets[0].attr] = clients[st.value.func.id]
            for fdef in node.body:
                if not isinstance(fdef, ast.FunctionDef) or fdef.name == "__init__":
                    continue
                for c in ast.walk(fdef):
                    if not isinstance(c, ast.Call):
                        continue
                    target, factor = c.func, None
                    if getattr(c.func, "id", "") == "retry_call":
                        target = c.args[0]
                        kw = {k.arg: k.value.value for k in c.keywords}
                        a = kw.get("attempts", helper_defaults["attempts"])
                        p = Fraction(str(kw.get("pause_seconds", helper_defaults["pause_seconds"]))) * 1000
                        factor = (a, p)
                    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Attribute) \
                            and getattr(target.value.value, "id", "") == "self" and target.value.attr in attrs:
                        cname, ops = attrs[target.value.attr]
                        t = ops[target.attr]
                        if factor:
                            t = factor[0] * t + (factor[0] - 1) * factor[1]
                        if t > d:
                            found.append((name, path.relative_to(repo).as_posix(), fdef.name,
                                          f"{cname}.{target.attr}"))
    return sorted(set(found))


# ---- answers ------------------------------------------------------------------------------------------------------

def as_json(entries):
    return json.dumps([dict(zip(("service", "file", "function", "callee"), e)) for e in entries], indent=2) + "\n"


def main():
    rng = random.Random(SEED)
    services = build(rng)
    by_name = {s.name: s for s in services}
    order = [s.name for s in services]
    rng.shuffle(order)
    slots = [n for n, count in zip(order, PER_SERVICE) for _ in range(count)]
    rng.shuffle(slots)
    kinds = [None] * len(slots)
    fits = {"plain-ms": lambda n: by_name[n].ms_config, "base-small": lambda n: by_name[n].base_deadline is None}
    for kind in sorted(VIOLATIONS, key=lambda k: k not in fits):
        free = [i for i, k in enumerate(kinds) if k is None and fits.get(kind, bool)(slots[i])]
        kinds[rng.choice(free)] = kind
    tight = set(rng.sample(range(len(slots)), TIGHT))
    planted = {}
    for i, (name, kind) in enumerate(zip(slots, kinds)):
        if kind == "base-small" and by_name[name].base_deadline is not None:
            raise AssertionError(f"{name} has a base deadline already")
        planted.setdefault(kind, []).append(plant(rng, by_name[name], kind, i in tight))
    for kind in NEAR_MISSES:
        pool = [n for n in order if (kind != "base-big" or (by_name[n].base_deadline or 0) >= 20000)
                and len([c for c in by_name[n].clients if c not in by_name[n].locked]) > 1]
        name = rng.choice(pool)
        planted.setdefault(kind, []).append(plant(rng, by_name[name], kind))
    fill(rng, services)
    for svc in services:
        spread_ranks(rng, svc)

    truth = over(services)
    want = sorted({s for k in set(VIOLATIONS) for _, s in planted[k]})
    assert truth == want, (len(truth), len(want), sorted(set(truth) ^ set(want)))
    near = {k: [s for _, s in planted[k]] for k in set(NEAR_MISSES)}
    for k, sites in near.items():
        assert not set(sites) & set(truth), k
    flipped = {
        "prod-lowers": over(services, prod=False), "base-big": over(services, base_class=False),
        "helper-default": over(services, helper_attempts=3), "loop": over(services, loop_factor=2),
        "pinned": over(services, pinned=False), "staging": over(services, staging=True),
        "prod-deadline-up": over(services, prod=False),
    }
    for k, alt in flipped.items():
        assert set(near[k]) <= set(alt), k

    repo = HERE / "repo"
    for folder in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / folder, ignore_errors=True)
    render(services, rng, repo)
    for path in sorted(repo.rglob("*.py")):
        compile(path.read_text(encoding="utf-8"), str(path), "exec")
    second = read_back(repo)
    assert second == truth, sorted(set(second) ^ set(truth))

    calls = sum(len(h.calls()) for s in services for h in s.handlers)
    no_prod = over(services, prod=False)
    assert no_prod != truth
    timed = timings(services)
    ratio = {k: v[0] / v[1] for k, v in timed.items()}
    per_service = [sum(1 for e in truth if e[0] == svc.name) for svc in services]
    assert max(per_service) <= 3 and 16 <= len(truth) <= 20 and per_service.count(0) >= 6, per_service
    assert sum(1 for e in truth if timed[e][2] >= 3) * 3 >= len(truth)
    near_clean = [k for k in timed if k not in truth and Fraction(85, 100) <= ratio[k] <= Fraction(99, 100)]
    assert len(near_clean) >= 25 and sum(1 for k in near_clean if ratio[k] > Fraction(95, 100)) >= 5
    ties = [k for k in timed if ratio[k] == 1]
    assert ties and all(float_exact(timed[k][3], timed[k][5]) for k in ties)
    close_over = [e for e in truth if ratio[e] <= Fraction(105, 100) and deciding_detail(*timed[e][3:])]
    assert len(close_over) >= 5 and all(ratio[e] >= Fraction(101, 100) for e in truth)
    assert all(abs(w - d) >= 10 for k, (w, d, *_) in timed.items() if k not in ties)
    write(HERE / "solution" / ANSWER, as_json(truth))
    write(HERE / "right" / "reverse-order" / ANSWER, as_json(list(reversed(truth))))
    write(HERE / "right" / "byte-order-mark" / ANSWER, "\ufeff" + as_json(truth))
    shuffled = [dict(zip(("callee", "function", "file", "service"), (e[3], e[2], e[1], e[0]))) for e in truth]
    rng.shuffle(shuffled)
    write(HERE / "right" / "keys-reordered-and-spaced" / ANSWER,
          "[\n" + ",\n".join("  {  " + ",   ".join(f'"{k}" :  "{v}"' for k, v in e.items()) + "  }" for e in shuffled)
          + "\n]\n\n")
    gone = planted["wrapper"][0][1]
    close = rng.choice(close_over)
    listed = rng.choice(sorted(k for k in near_clean if ratio[k] > Fraction(95, 100)))
    wrong = {
        "client-wrapper-retry-missed": ([e for e in truth if e != gone], f"missing {gone[1]} {gone[2]} -> {gone[3]}"),
        "no-production-overrides": (no_prod, None),
        "empty-list": ([], "missing"),
        "just-over-site-missed": ([e for e in truth if e != close], f"missing {close[1]} {close[2]} -> {close[3]}"),
        "just-within-site-listed": (sorted(truth + [listed]), f"extra {listed[1]} {listed[2]} -> {listed[3]}"),
        "time-equal-to-deadline-listed": (sorted(truth + [ties[0]]),
                                          f"extra {ties[0][1]} {ties[0][2]} -> {ties[0][3]}"),
    }
    for kind, label in (("base-big", "base-class-deadline-missed"), ("loop", "loop-counted-as-retries"),
                        ("helper-default", "retry-call-default-misread")):
        extra = near[kind][0]
        wrong[label] = (sorted(truth + [extra]), f"extra {extra[1]} {extra[2]} -> {extra[3]}")
    twice = rng.randrange(len(truth))
    at = rng.randrange(twice + 1, len(truth) + 1)
    wrong["duplicate-entry"] = (truth[:at] + [truth[twice]] + truth[at:], f"duplicate entry {at + 1}")
    for label, (entries, expect) in wrong.items():
        write(HERE / "wrong" / label / ANSWER, as_json(entries))
        if expect is None:
            first = sorted(set(truth) - set(entries))
            extra = sorted(set(entries) - set(truth))
            e = first[0] if first else extra[0]
            expect = f"{'missing' if first else 'extra'} {e[1]} {e[2]} -> {e[3]}"
        write(HERE / "wrong" / label / "expect.txt", expect + "\n")
    write(HERE / "wrong" / "other-file-changed" / ANSWER, as_json(truth))
    write(HERE / "wrong" / "other-file-changed" / "RETRY_BUDGETS.md", RULES + "\n")
    write(HERE / "wrong" / "other-file-changed" / "expect.txt", "RETRY_BUDGETS.md was changed or removed\n")
    write(HERE / "wrong" / "not-json" / ANSWER, as_json(truth)[:-40])
    write(HERE / "wrong" / "not-json" / "expect.txt", f"{ANSWER} isn't valid JSON\n")

    size = sum(len(p.read_text(encoding="utf-8")) for p in repo.rglob("*") if p.is_file())
    print(f"{calls} call sites, {len(truth)} over budget in {len({e[0] for e in truth})} services, "
          f"{sum(len(v) for v in near.values())} near misses, repo {size} characters, "
          f"{len(list(repo.rglob('*.*')))} files; without production overrides {len(no_prod)}; "
          f"per service {per_service}; "
          f"{len(near_clean)} within at 85 to 99%, {len(ties)} equal, {len(close_over)} over by 1 to 5%: "
          + "; ".join(f"{e[1]} {e[3]} {float(ratio[e]):.4f} ({', '.join(deciding_detail(*timed[e][3:]))})"
                      for e in close_over))


if __name__ == "__main__":
    main()
