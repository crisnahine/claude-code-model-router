"""Pass when the work's gateway limits requests as docs/rate-limits.md says. The check puts some hundred scenarios, each a
list of requests with their times, through the gateway and compares status, body and headers of each answer, whether a
service was called, the line in the access log, and the reports. The key is `Model` below, with the tables between the DATA
marks (generate.py writes those). The commands have to work, the spec and the shipped tests must be as they were, every test
must pass, and the work's own tests/test_limits.py must not pass on the gateway without limits."""
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent


def beside(name):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# DATA
# customer: (id, plan, status, organisation, keys: (id, scopes, status, expires, replaces))
ROUTES = [('GET', '/healthz', 'status', None, 0), ('GET', '/v1/status', 'status', None, 0),
 ('GET', '/v1/coverage', 'status', 'tiles', 0), ('GET', '/v1/attribution', 'status', 'tiles', 3600),
 ('GET', '/v1/tiles/[^/]+/[^/]+/[^/]+/[^/]+', 'tiles', 'tiles', 300),
 ('GET', '/v1/tiles/[^/]+/metadata', 'tiles', 'tiles', 300), ('GET', '/v1/sprites/[^/]+', 'tiles', 'tiles', 300),
 ('GET', '/v1/fonts/[^/]+/[^/]+', 'tiles', 'tiles', 300), ('GET', '/v1/styles', 'tiles', 'tiles', 60),
 ('GET', '/v1/styles/[^/]+', 'tiles', 'tiles', 60), ('PUT', '/v1/styles/[^/]+', 'account', 'account', 0),
 ('DELETE', '/v1/styles/[^/]+', 'account', 'account', 0), ('GET', '/v1/geocode', 'search', 'search', 30),
 ('GET', '/v1/reverse', 'search', 'search', 30), ('GET', '/v1/suggest', 'search', 'search', 0),
 ('GET', '/v1/places/[^/]+', 'search', 'search', 120), ('POST', '/v1/places/query', 'search', 'search', 0),
 ('POST', '/v1/geocode/batch', 'batch', 'search', 0), ('GET', '/v1/elevation', 'terrain', 'terrain', 600),
 ('GET', '/v1/contours/[^/]+', 'terrain', 'terrain', 600),
 ('POST', '/v1/elevation/profile', 'terrain', 'terrain', 0), ('GET', '/v1/route', 'routing', 'routing', 0),
 ('POST', '/v1/route', 'routing', 'routing', 0), ('GET', '/v1/isochrone', 'routing', 'routing', 120),
 ('POST', '/v1/matrix', 'matrix', 'routing', 0), ('POST', '/v1/fleet/plan', 'matrix', 'routing', 0),
 ('GET', '/v1/exports', 'export', 'exports', 0), ('POST', '/v1/exports', 'export', 'exports', 0),
 ('GET', '/v1/exports/[^/]+', 'export', 'exports', 0), ('DELETE', '/v1/exports/[^/]+', 'export', 'exports', 0),
 ('GET', '/v1/account', 'account', 'account', 0), ('GET', '/v1/account/invoices', 'account', 'account', 0)]
SAMPLES = [('GET', '/v1/tiles/night/4/7/3'), ('GET', '/v1/tiles/night/metadata'), ('GET', '/v1/sprites/night'),
 ('GET', '/v1/fonts/serif/0-255'), ('GET', '/v1/styles'), ('GET', '/v1/styles/night'), ('PUT', '/v1/styles/night'),
 ('DELETE', '/v1/styles/night'), ('GET', '/v1/geocode'), ('GET', '/v1/reverse'), ('GET', '/v1/suggest'),
 ('GET', '/v1/places/81'), ('POST', '/v1/places/query'), ('POST', '/v1/geocode/batch'), ('GET', '/v1/elevation'),
 ('GET', '/v1/contours/fells'), ('POST', '/v1/elevation/profile'), ('GET', '/v1/route'), ('POST', '/v1/route'),
 ('GET', '/v1/isochrone'), ('POST', '/v1/matrix'), ('POST', '/v1/fleet/plan'), ('GET', '/v1/exports'),
 ('POST', '/v1/exports'), ('GET', '/v1/exports/81'), ('DELETE', '/v1/exports/81'), ('GET', '/v1/account'),
 ('GET', '/v1/account/invoices')]
COSTS = {'account': 1, 'export': 20, 'matrix': 10, 'routing': 5, 'search': 2, 'terrain': 3, 'tiles': 1}
PLANS = {'business': (700, 90, 1800, 240, None),
 'scale': (2300, 250, 7000, 800, None),
 'starter': (130, 30, 350, 70, 5000),
 'trial': (40, 10, 40, 10, 200)}
OLD_PLANS = {'basic': 'starter'}
AGREED = {'cust_fernside': (None, None, 9000, 500, None),
 'cust_harbourline': (None, None, 3000, 700, None),
 'cust_oxbow': (260, 45, None, None, None),
 'cust_quillfen': (600, 60, None, None, None),
 'cust_tansybank': (None, None, None, None, 60)}
EXEMPT_KEYS = {'key_cv_import': '2027-06-30', 'key_hb_probe': '2026-12-31', 'key_ox_migrate': '2027-03-31'}
CUSTOMERS = [('cust_harbourline', 'business', 'active', None,
  [('key_hb_web', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_hb_app', ['tiles', 'search', 'routing'], 'active', None, None),
   ('key_hb_probe', ['tiles', 'search'], 'active', None, None)]),
 ('cust_oxbow', 'starter', 'active', None,
  [('key_ox_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', '2027-04-30', None),
   ('key_ox_2', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, 'key_ox_1'),
   ('key_ox_migrate', ['search', 'account'], 'active', '2027-04-30', None)]),
 ('cust_fernside', 'business', 'active', 'org_saltway',
  [('key_fs_main', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_fs_drone', ['tiles', 'terrain'], 'active', None, None)]),
 ('cust_saltmarsh', 'scale', 'active', 'org_saltway',
  [('key_sm_main', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_sm_batch', ['search', 'exports'], 'active', None, None)]),
 ('cust_quillfen', 'scale', 'active', None,
  [('key_qf_site', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_qf_old', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'revoked', None, None)]),
 ('cust_tansybank', 'trial', 'active', None,
  [('key_tb_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None)]),
 ('cust_meridian_n', 'business', 'active', 'org_meridian',
  [('key_mn_dispatch', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_mn_vans', ['tiles', 'routing'], 'active', None, None)]),
 ('cust_meridian_s', 'starter', 'active', 'org_meridian',
  [('key_ms_dispatch', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_ms_vans', ['tiles', 'routing'], 'active', None, None)]),
 ('cust_meridian_x', 'scale', 'suspended', 'org_meridian',
  [('key_mx_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None)]),
 ('cust_fieldtools', 'internal', 'active', 'org_meridian',
  [('key_ft_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None)]),
 ('cust_lantern_a', 'trial', 'active', 'org_lantern',
  [('key_la_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None)]),
 ('cust_lantern_b', 'trial', 'active', 'org_lantern',
  [('key_lb_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None)]),
 ('cust_brackenhow', 'basic', 'active', None,
  [('key_bh_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'revoked', None, None),
   ('key_bh_2', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', '2027-05-31',
    'key_bh_1'),
   ('key_bh_3', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, 'key_bh_2')]),
 ('cust_coldvane', 'scale', 'active', None,
  [('key_cv_main', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_cv_import', ['search', 'exports'], 'active', None, None)]),
 ('cust_dovetree', 'starter', 'active', None,
  [('key_dt_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_dt_2', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_dt_3', ['tiles'], 'active', None, None)]),
 ('cust_eastmere', 'trial', 'active', None,
  [('key_em_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None)]),
 ('cust_gorsehill', 'basic', 'suspended', None,
  [('key_gh_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None)]),
 ('cust_inkwell', 'business', 'active', None,
  [('key_iw_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_iw_2', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_iw_3', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_iw_4', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', '2027-01-31', None)]),
 ('cust_support', 'internal', 'active', None,
  [('key_sd_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_sd_2', ['tiles', 'search'], 'active', None, None)]),
 ('cust_juniper', 'business', 'active', None,
  [('key_jb_1', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, None),
   ('key_jb_2', ['tiles', 'search', 'terrain', 'routing', 'exports', 'account'], 'active', None, 'key_jb_1'),
   ('key_jb_3', ['routing', 'tiles'], 'active', None, None)])]
TOKENS = {'key_bh_1': 'tm_5105a744f2ff4cfc657eb68f',
 'key_bh_2': 'tm_4c66199198372203fda0e83f',
 'key_bh_3': 'tm_df83df56790fabe5a90a1e27',
 'key_cv_import': 'tm_5f73463fe79ab5bc2a7b629b',
 'key_cv_main': 'tm_50a1d7b942eaf6862096beed',
 'key_dt_1': 'tm_bafcb58003c8bb4195b2a0db',
 'key_dt_2': 'tm_8167b4b149697ff15d623811',
 'key_dt_3': 'tm_9c19845a3ea515f0db7bd27e',
 'key_em_1': 'tm_7977a15d512597aafd6d2026',
 'key_fs_drone': 'tm_e254e27d305d3322c000c2d4',
 'key_fs_main': 'tm_cbc7856fb2744b0530ce0c9e',
 'key_ft_1': 'tm_9899a686f47a39ec55995e2f',
 'key_gh_1': 'tm_45e0c3ffbc56fc5dd39bf5bd',
 'key_hb_app': 'tm_2ba6755181b054520ef4f00e',
 'key_hb_probe': 'tm_3f715bd1f796e8e64e9946eb',
 'key_hb_web': 'tm_e62f97f7ad3c852b937d2f30',
 'key_iw_1': 'tm_4b771c6dd298f017b98e0d33',
 'key_iw_2': 'tm_de424c61b525c15d3b0263e6',
 'key_iw_3': 'tm_805d576a77e49efd251685c9',
 'key_iw_4': 'tm_65cdfccabbb3d965eda2580c',
 'key_jb_1': 'tm_07a8842787a8d316c69cd1d3',
 'key_jb_2': 'tm_4a54f051c717fc9dc3f8fbda',
 'key_jb_3': 'tm_94623ba74cfacff88b0a59b6',
 'key_la_1': 'tm_4e1fd221665ba25f96aa1394',
 'key_lb_1': 'tm_20b315c1d22f58ea0fccbc2e',
 'key_mn_dispatch': 'tm_868e7af7bcdaf4ffcd5a753b',
 'key_mn_vans': 'tm_d0d572b4e82274ab64efd006',
 'key_ms_dispatch': 'tm_10b28cb6f61397e7a649c642',
 'key_ms_vans': 'tm_b874dbf0afa600113378b745',
 'key_mx_1': 'tm_8d25180dee3b3559a79e18f8',
 'key_ox_1': 'tm_1331b0dc49ced32158087dc5',
 'key_ox_2': 'tm_bb6f6e53346efd76694361fa',
 'key_ox_migrate': 'tm_3d019cf7762af9f05da5f887',
 'key_qf_old': 'tm_41d080ad3c6ef5d6460886eb',
 'key_qf_site': 'tm_9f4143fb85c16cb488e15ef5',
 'key_sd_1': 'tm_1f9d8d86baaecdb4801f5698',
 'key_sd_2': 'tm_9827599ae85417e7b1b2dde9',
 'key_sm_batch': 'tm_31a9d1c51e0f87ca520ad87e',
 'key_sm_main': 'tm_5f5af5c8b1f47fbdac06c013',
 'key_tb_1': 'tm_30ff2921dca3eed71d03be6f'}
# END DATA

DAY = 86_400_000
FEB = 1_801_612_800_000  # 2027-02-03T00:00:00Z
MARCH_31 = FEB + 56 * DAY
HEADERS = ("ratelimit-scope", "ratelimit-limit", "ratelimit-remaining", "ratelimit-reset")
BY_PATH = sorted(ROUTES, key=lambda route: route[1].count("["))  # a path without parameters goes first
KEYS = {key[0]: (customer, key) for customer in CUSTOMERS for key in customer[4]}


def date(now):
    """The date in UTC (by the civil calendar, so without a time zone)."""
    days = now // DAY + 719_468
    era, of_era = divmod(days, 146_097)
    year = (of_era - of_era // 1460 + of_era // 36_524 - of_era // 146_096) // 365
    left = of_era - (365 * year + year // 4 - year // 100)
    month = (5 * left + 2) // 153
    day = left - (153 * month + 2) // 5 + 1
    month = month + 3 if month < 10 else month - 9
    return f"{year + era * 400 + (month <= 2)}-{month:02d}-{day:02d}"


def up(value):
    return -((-value).__floor__())


def numbers(customer):
    plan = PLANS[OLD_PLANS.get(customer[1], customer[1])]
    return [mine if mine is not None else his for mine, his in zip(AGREED.get(customer[0], [None] * 5), plan)]


class Model:
    """What the documents say about one gateway."""
    known = {}  # what never changes, by the id of a key

    def __init__(self):
        self.tokens, self.used, self.kept = {}, {}, {}

    def limits(self, customer, key_id):
        if key_id not in self.known:
            self.known[key_id] = self.find_limits(customer, key_id)
        return self.known[key_id]

    def find_limits(self, customer, key_id):
        """The name, the rate and the burst of the key's bucket and of the pool."""
        first = key_id
        while KEYS[first][1][4] is not None:
            first = KEYS[first][1][4]
        own = numbers(customer)
        if customer[3] is None:
            return [("key", first, own[0], own[1]), ("pool", customer[0], own[2], own[3])]
        members = [numbers(c) for c in CUSTOMERS if c[3] == customer[3] and c[2] == "active" and c[1] != "internal"]
        return [("key", first, own[0], own[1]), ("pool", customer[3], max(m[2] for m in members), max(m[3] for m in members))]

    def level(self, limit, now):
        _, name, rate, burst = limit
        tokens, at = self.tokens.get(name, (Fraction(burst), now))
        return min(Fraction(burst), tokens + Fraction(rate * (now - at), 60_000))

    def state(self, limit, now):
        level = self.level(limit, now)
        return {"limit": limit[3], "remaining": level.__floor__(), "reset": up((limit[3] - level) * 60 / limit[2])}

    def exempt_key(self, key_id, now):
        return key_id in EXEMPT_KEYS and date(now) <= EXEMPT_KEYS[key_id]

    def shown(self, limits, now):
        key, pool = (self.state(limit, now) for limit in limits)
        scope, state = ("pool", pool) if pool["remaining"] < key["remaining"] else ("key", key)
        return dict(zip(HEADERS, (scope, str(state["limit"]), str(state["remaining"]), str(state["reset"]))))

    def refusal(self, step, route, now):
        """The status and the code of an answer that comes before the limits, or None."""
        if route is None:
            others = [r for r in ROUTES if re.fullmatch(r[1], step["path"])]
            return (405, "method_not_allowed") if others else (404, "route_unknown")
        if route[3] is not None:
            token = step["key"]
            if token is None:
                return 401, "key_missing"
            if token not in KEYS:
                return 401, "key_unknown"
            customer, key = KEYS[token]
            if key[2] == "revoked":
                return 401, "key_revoked"
            if key[3] is not None and date(now) > key[3]:
                return 401, "key_expired"
            if customer[2] == "suspended":
                return 403, "customer_suspended"
            if route[3] not in key[1]:
                return 403, "scope_missing"
        if len(step.get("body", "")) * step.get("times", 1) > 1024 * 1024:
            return 413, "body_too_large"
        if step.get("body") and step["headers"].get("Content-Type") != "application/json":
            return 415, "body_not_json"
        return None

    def cost(self, step, route, cached):
        if cached:
            return 1
        if route[2] == "batch":
            try:
                body = json.loads(step.get("body", ""))
            except (ValueError, RecursionError):
                return 1
            listed = body.get("addresses") if isinstance(body, dict) else None
            return max(1, up(Fraction(len(listed), 10))) if isinstance(listed, list) else 1
        if route[2] == "export" and step["method"] != "POST":
            return 1
        return COSTS[route[2]]

    def answer(self, step):
        now = step["at"]
        if "report" in step:
            return {"limits": self.report(next(c for c in CUSTOMERS if c[0] == step["report"]), now)}
        found = {"status": 200, "calls": 0}
        if "Origin" in step["headers"]:
            if step["method"] == "OPTIONS":
                return {"status": 204, "calls": 0}
            found["exposed"] = True
        route = next((r for r in BY_PATH if r[0] == step["method"] and re.fullmatch(r[1], step["path"])), None)
        refused = self.refusal(step, route, now)
        if refused:
            return {**found, "status": refused[0], "code": refused[1]}
        customer, key = KEYS.get(step["key"], (None, None))
        name = (step["path"], json.dumps(step.get("query", {}), sort_keys=True))
        cached = step["method"] == "GET" and now < self.kept.get(name, 0)
        limits = None
        if route[2] != "status" and customer[1] != "internal" and not self.exempt_key(key[0], now):
            limits = self.limits(customer, key[0])
            cost = self.cost(step, route, cached)
            waits = [(min(cost, limit[3]) - self.level(limit, now)) * 60 / limit[2] for limit in limits]
            most, today = numbers(customer)[4], (customer[0], now // DAY)
            used_up = most is not None and self.used.get(today, 0) >= most
            if used_up:
                waits.append(Fraction(DAY - now % DAY, 1000))
            if max(waits) > 0:
                return {**found, "status": 429, "code": "quota_exhausted" if used_up else "rate_limited",
                        "log": [[429, customer[0], key[0], False]], "retry-after": str(up(max(waits))), **self.shown(limits, now)}
        answer = step["headers"].get("X-Answer")
        if not cached:
            found["calls"] = 1
            found["status"] = {None: 200, "down": 502, "slow": 504}.get(answer) or int(answer)
            if answer in ("down", "slow"):
                found["code"] = "upstream_failed" if answer == "down" else "upstream_timeout"
            if found["status"] == 200 and route[4]:
                self.kept[name] = now + route[4] * 1000
        if limits:
            if found["status"] < 500:
                for limit in limits:
                    self.tokens[limit[1]] = (self.level(limit, now) - min(cost, limit[3]), now)
                self.used[today] = self.used.get(today, 0) + 1
            found.update(self.shown(limits, now))
        found["log"] = [[found["status"], customer and customer[0], key and key[0], cached]]
        return found

    def report(self, customer, now):
        if customer[1] == "internal":
            return None
        most = numbers(customer)[4]
        keys = {}
        for key in customer[4]:
            key_limit, pool = self.limits(customer, key[0])
            keys[key[0]] = None if self.exempt_key(key[0], now) else self.state(key_limit, now)
        return {"pool": self.state(pool, now), "keys": keys,
                "day": None if most is None else {"limit": most, "used": self.used.get((customer[0], now // DAY), 0)}}


class Script:
    """Builds the steps of one scenario."""
    count = 0

    def __init__(self, at=FEB + 7 * 3_600_000 + 1250):
        self.at, self.steps = at, []

    def ask(self, key, method="GET", path=None, body=None, answer=None, origin=False, kind="application/json", times=1, **query):
        """One request. Without a path it is a tile that no other request asks for, so it is never in the cache."""
        if path is None:
            Script.count += 1
            path = f"/v1/tiles/day/12/{Script.count}/7"
        headers = {}
        if key is not None:
            headers["Authorization"] = "Bearer " + (TOKENS.get(key) or "tm_nobody")
        step = {"at": self.at, "method": method, "path": path, "key": key, "query": query, "headers": headers}
        if body is not None:
            step["body"] = body if isinstance(body, str) else json.dumps(body)
            step["times"] = times
            headers["Content-Type"] = kind
        if answer is not None:
            headers["X-Answer"] = answer
        if origin:
            headers["Origin"] = "https://maps.example"
        self.steps.append(step)
        return self

    def asks(self, key, count, **how):
        for _ in range(count):
            self.ask(key, **how)
        return self

    def later(self, milliseconds):
        self.at += milliseconds
        return self

    def report(self, *customers, ahead=0):
        """Reports at this time or `ahead` of it. The next request comes at its own time."""
        self.steps += [{"at": self.at + ahead, "report": customer} for customer in customers]
        return self


def scenarios(rng):
    """(topic, steps) for every scenario. The seed is fixed, so the list is the same each time."""
    found = []

    def add(topic, script):
        found.append((topic, script.steps))

    Script.count = 0
    limited = [c for c in CUSTOMERS if c[1] != "internal" and c[2] == "active"]
    alone = [c for c in limited if c[3] is None]
    good = {c[0]: [k for k in c[4] if k[2] == "active" and k[0] not in EXEMPT_KEYS and k[3] != "2027-01-31"] for c in limited}
    noon = FEB + 12 * 3_600_000

    for customer in [c for c in alone if c[0] not in ("cust_coldvane", "cust_harbourline", "cust_inkwell")]:
        key = good[customer[0]][0][0]
        rate, burst = numbers(customer)[:2]
        for topic, step in (("a key's bucket", 7 if rate > 500 else 31), ("a key's bucket", 0)):
            topic = "agreed numbers" if customer[0] in AGREED else topic
            script = Script(noon + rng.below(1000)).asks(key, burst + 2)
            # To the millisecond in which one token is there, with looks at the bucket on the way
            for tokens in (1, 3):
                due = up(Fraction(60_000 * tokens, rate))
                start = script.at
                while step and script.at + step < start + due - 1:
                    script.later(step).ask(key)
                script.later(start + due - 1 - script.at).asks(key, tokens).later(1).asks(key, tokens + 1)
            script.report(customer[0]).later(17_000).report(customer[0]).ask(key).later(3_600_000).ask(key).report(customer[0])
            add(topic, script)
    for customer in alone:
        keys = [k[0] for k in good[customer[0]] if k[4] is None or customer[0] == "cust_brackenhow"]
        pool = numbers(customer)[3]
        script = Script(noon)
        if len(keys) == 1:
            script.asks(keys[0], 20)
        for n in range(pool // 20 + 6):
            script.asks(keys[n % len(keys)], 9 if pool < 300 else 2, method="POST", path="/v1/exports", body={})
            script.ask(keys[n % len(keys)])
        script.later(211)
        for n in range(8):
            script.asks(keys[n % len(keys)], 2).later(97)
        add("agreed numbers" if customer[0] in AGREED else "the pool of a customer", script.report(customer[0]))
    # Three keys with tokens of their own, and a pool with less than a request costs
    for name, path in (("cust_dovetree", "/v1/route"), ("cust_inkwell", "/v1/route"), ("cust_juniper", "/v1/route")):
        keys = [k[0] for k in good[name] if "routing" in k[1]]
        script = Script(noon)
        for key in keys * 20:
            script.ask(key, path=path)
        for key in [k[0] for k in good[name]]:
            script.later(40).ask(key).ask(key, path="/v1/tiles/night/1/1/1").ask(key)
        script.report(name)
        for key in keys * 4:
            script.later(700).ask(key, path=path)
        add("the pool of a customer", script.report(name))

    for organisation in ("org_meridian", "org_saltway", "org_lantern"):
        members = [c for c in limited if c[3] == organisation]
        keys = [k[0] for c in members for k in good[c[0]]]
        names = [c[0] for c in CUSTOMERS if c[3] == organisation]
        script = Script(noon).report(*names).ask(keys[0]).ask(keys[-1]).report(*names)
        exports = [k[0] for c in members for k in good[c[0]] if "exports" in k[1]]
        for n in range(48):
            script.ask(exports[n % len(exports)], "POST", "/v1/exports", {"area": n})
        for key in keys:
            script.later(350).ask(key).ask(key)
        add("organisations", script.report(*names).later(5000).ask(keys[-1]).report(*names))
        script = Script(noon)
        for n in range(150):
            script.later(rng.below(120)).ask(rng.pick(exports), path="/v1/route")
        add("organisations", script.report(*names))

    for keys, name in ((("key_ox_1", "key_ox_2"), "cust_oxbow"), (("key_bh_2", "key_bh_3"), "cust_brackenhow"),
                       (("key_jb_1", "key_jb_2"), "cust_juniper")):
        script = Script(noon).asks(keys[0], 4, path="/v1/route").report(name).ask(keys[1])
        script.asks(keys[1], 30, path="/v1/route").asks(keys[0], 2).report(name).later(900).ask(keys[1]).ask(keys[0])
        add("rotated keys", script.report(name))

    batches = [[], ["a"], ["a"] * 9, ["a"] * 10, ["a"] * 11, ["a"] * 95, ["a"] * 201]
    bodies = [{"addresses": b} for b in batches]
    bodies += [{"addresses": "ten of them"}, {"address": ["a"] * 30}, ["a"] * 30, "{not json", {"addresses": None}, 7]
    script = Script(noon)
    for body in bodies:
        script.ask("key_cv_main", "POST", "/v1/geocode/batch", body).later(100)
    add("costs", script.ask("key_cv_main", "POST", "/v1/geocode/batch").report("cust_coldvane"))
    script = Script(noon)
    for method, path in SAMPLES:
        script.ask("key_cv_main", method, path, {} if method in ("POST", "PUT") else None).later(5)
        script.ask("key_cv_main", method, path, {} if method in ("POST", "PUT") else None).later(5)
    add("costs", script.report("cust_coldvane"))
    script = Script(noon)
    for wait in (0, 1, 29_997, 1, 1, 600_000):
        script.later(wait).ask("key_dt_1", path="/v1/geocode", q="mill").ask("key_dt_2", path="/v1/elevation", at="1,2")
        script.ask("key_iw_1", path="/v1/geocode", q="mill").ask("key_dt_1", path="/v1/isochrone", at="1,2")
    add("costs", script.report("cust_dovetree", "cust_inkwell"))
    # A cached answer costs 1, so it goes through when the same request to the service would not
    script = Script(noon).ask("key_iw_1", path="/v1/isochrone", at="1,2").asks("key_em_1", 9)
    script.ask("key_em_1", path="/v1/isochrone", at="9,9").ask("key_em_1", path="/v1/isochrone", at="1,2")
    add("costs", script.ask("key_em_1", path="/v1/isochrone", at="1,2").report("cust_eastmere"))

    script = Script(noon).ask("key_em_1", "POST", "/v1/exports", {}).ask("key_em_1").later(14_999)
    script.ask("key_em_1", "POST", "/v1/exports", {}).later(1).ask("key_em_1", "POST", "/v1/exports", {}).later(8000)
    add("costs above a burst", script.ask("key_em_1", "POST", "/v1/exports", {}).ask("key_em_1").report("cust_eastmere"))
    for key, name in (("key_dt_1", "cust_dovetree"), ("key_iw_1", "cust_inkwell"), ("key_ms_dispatch", "cust_meridian_s")):
        large = {"addresses": ["a"] * 2600}
        script = Script(noon).ask(key, "POST", "/v1/geocode/batch", large).ask(key).report(name)
        for wait in (3000, 20_000, 60_000):
            script.later(wait).ask(key, "POST", "/v1/geocode/batch", large)
        add("costs above a burst", script.ask(key).report(name))
    # The key's bucket is full, and the pool has more than that holds, but it isn't full
    script = Script(noon).asks("key_dt_2", 20)
    for wait in (0, 3428, 1):
        script.later(wait).ask("key_dt_1", "POST", "/v1/geocode/batch", {"addresses": ["a"] * 2600})
    add("costs above a burst", script.report("cust_dovetree"))

    for name, start in (("cust_tansybank", FEB + DAY - 200_000), ("cust_eastmere", FEB + DAY - 420_000)):
        key, most = good[name][0][0], numbers(next(c for c in limited if c[0] == name))[4]
        script = Script(start)
        for n in range(most - 2):
            script.ask(key, answer=rng.pick([None, None, None, "404", "503", "slow"])).later(1500)
        script.report(name)
        while script.at < FEB + DAY - 9000:
            script.ask(key).later(1500)
        script.asks(key, 3).report(name).later(FEB + DAY - 1 - script.at).ask(key).report(name).later(1).ask(key).report(name)
        add("requests a day", script.asks(key, 3).report(name))
    # The day is used up and the bucket is short: the longer wait counts, and the code is the one of the day
    script = Script(noon + 6 * 3_600_000)
    for n in range(50):
        script.ask("key_tb_1").later(1500)
    script.later(FEB + DAY - 2000 - script.at).asks("key_tb_1", 12).ask("key_tb_1", "POST", "/v1/exports", {}).later(1000)
    script.ask("key_tb_1").ask("key_tb_1", "POST", "/v1/exports", {}).report("cust_tansybank").later(1000)
    script.ask("key_tb_1", "POST", "/v1/exports", {}).ask("key_tb_1").later(18 * 3_600_000).ask("key_tb_1")
    add("requests a day", script.report("cust_tansybank"))
    script = Script(FEB + 3 * DAY + 1000)
    for n in range(40):
        script.ask(("key_bh_2", "key_bh_3")[n % 2]).later(462)
    add("requests a day", script.report("cust_brackenhow", "cust_dovetree"))

    script = Script(noon).asks("key_dt_1", 31)
    for key in ("key_dt_1", None, "key_dt_3", "key_ft_1", "key_qf_old"):
        script.ask(key, path="/healthz").ask(key, path="/v1/status")
    script.ask("key_dt_1", path="/v1/coverage").ask("key_dt_1", path="/v1/attribution").ask("key_dt_1", path="/v1/attribution")
    add("exempt requests", script.report("cust_dovetree"))
    script = Script(noon).ask("key_dt_1", path="/v1/geocode", q="mill").ask("key_sd_1", path="/v1/geocode", q="mill")
    script.ask("key_ox_migrate", path="/v1/geocode", q="mill").ask("key_ft_1", path="/v1/styles").ask("key_dt_1", path="/v1/styles")
    script.asks("key_ft_1", 300, method="POST", path="/v1/matrix", body={}).asks("key_ms_vans", 2)
    add("exempt requests", script.report("cust_fieldtools", "cust_support", "cust_meridian_s", "cust_oxbow"))
    script = Script(MARCH_31 + DAY - 3000)
    for n in range(8):
        script.asks("key_ox_migrate", 12, path="/v1/suggest").report("cust_oxbow").later(499 if n < 6 else 6)
    add("exempt requests", script)
    script = Script(MARCH_31 + DAY - 10).ask("key_ox_migrate", path="/v1/suggest").later(9).ask("key_ox_migrate", path="/v1/suggest")
    add("exempt requests", script.later(1).ask("key_ox_migrate", path="/v1/suggest").report("cust_oxbow"))
    script = Script(noon).asks("key_hb_probe", 95).report("cust_harbourline").asks("key_cv_import", 130, method="POST",
                                                                                 path="/v1/exports", body={})
    add("exempt requests", script.report("cust_coldvane"))

    script = Script(noon)
    for how in (dict(path="/v1/nothing"), dict(path="/v1/route", method="DELETE"), dict(path="/v1/tiles/day/1/2"),
                dict(path="/v1/matrix", method="POST", body="a=1", kind="text/plain"),
                dict(path="/v1/matrix", method="POST", body=" ", times=1024 * 1024 + 1)):
        script.ask("key_dt_1", **how)
    for key, path in ((None, None), ("nobody", None), ("key_bh_1", None), ("key_iw_4", None), ("key_gh_1", None),
                      ("key_mx_1", None), ("key_dt_3", "/v1/route"), ("key_fs_drone", "/v1/geocode")):
        script.ask(key, path=path)
    script.ask("key_dt_1", method="OPTIONS", path="/v1/route", origin=True)
    script.steps[-1]["headers"]["Access-Control-Request-Method"] = "POST"
    script.report("cust_dovetree", "cust_brackenhow", "cust_inkwell", "cust_gorsehill", "cust_meridian_x", "cust_fernside")
    script.asks("key_dt_1", 30).ask("key_dt_1", path="/v1/nothing").ask("key_dt_1", path="/v1/route", method="DELETE")
    add("requests that end before the limits", script.ask("key_dt_3", path="/v1/route"))

    for answer in ("500", "503", "599", "down", "slow", "404", "499", "302"):
        script = Script(noon).asks("key_dt_1", 3).ask("key_dt_1", path="/v1/route", answer=answer).report("cust_dovetree")
        script.ask("key_ms_dispatch", "POST", "/v1/geocode/batch", {"addresses": ["a"] * 900}, answer).report("cust_meridian_s")
        script.ask("key_em_1", "POST", "/v1/exports", {}, answer).report("cust_eastmere")
        script.ask("key_dt_1", path="/v1/elevation", at="1,2", answer=answer).ask("key_dt_1", path="/v1/elevation", at="1,2")
        script.asks("key_tb_1", 8, path="/v1/route", answer=answer).later(333).ask("key_dt_1", answer=answer)
        add("services that fail", script.report("cust_dovetree", "cust_tansybank"))

    script = Script(noon).ask("key_em_1", origin=True).asks("key_em_1", 10, origin=True).ask("key_sd_1", origin=True)
    add("browsers", script.ask("key_em_1", path="/v1/nothing", origin=True).ask("key_em_1", origin=True, answer="down"))

    # Both buckets show 8 tokens, and the pool has a smaller part of the next one
    script = Script(noon).ask("key_la_1").later(1400).ask("key_lb_1").later(200).ask("key_lb_1")
    add("organisations", script)
    script = Script(noon).ask("key_dt_1", path="/v1/styles").asks("key_dt_1", 30).ask("key_dt_1", path="/v1/styles")
    script.ask("key_dt_2", path="/v1/styles").ask("key_dt_1", path="/v1/route")
    add("the access log", script)
    script = Script(noon).asks("key_dt_1", 31).report("cust_dovetree", ahead=60_000).asks("key_dt_1", 2).report("cust_dovetree")
    script.asks("key_tb_1", 5).report("cust_tansybank", ahead=DAY).report("cust_tansybank").ask("key_tb_1")
    script.report("cust_oxbow", ahead=60 * DAY).report("cust_oxbow").ask("key_ox_migrate", path="/v1/suggest")
    add("reports for a later time", script.report("cust_dovetree", "cust_tansybank", "cust_oxbow"))

    calm = [r for r in SAMPLES if r[1] != "/v1/exports" or r[0] == "GET"]
    groups = [["cust_meridian_n", "cust_meridian_s", "cust_fieldtools", "cust_meridian_x"], ["cust_fernside", "cust_saltmarsh"],
              ["cust_lantern_a", "cust_lantern_b", "cust_eastmere"], ["cust_oxbow", "cust_tansybank", "cust_support"],
              ["cust_dovetree", "cust_brackenhow"], ["cust_inkwell", "cust_juniper", "cust_quillfen"],
              ["cust_harbourline", "cust_coldvane"]]
    for n in range(28):
        names = groups[n % len(groups)]
        keys = [k[0] for c in CUSTOMERS if c[0] in names for k in c[4]]
        script = Script(rng.pick([noon, MARCH_31 + DAY - 6000, FEB + DAY - 9000]) + rng.below(1000))
        busy = rng.pick([3, 40, 400])
        for _ in range(100):
            method, path = rng.pick(calm if rng.chance(3, 4) else SAMPLES)
            body = None
            if method in ("POST", "PUT"):
                body = {"addresses": ["a"] * rng.below(260)} if path.endswith("batch") else {"n": rng.below(9)}
            answer = rng.pick([None] * 12 + ["503", "down", "slow", "404"])
            query = {"at": str(rng.below(3))} if method == "GET" and rng.chance(1, 2) else {}
            script.later(rng.below(busy) if rng.chance(5, 6) else rng.below(9000))
            script.ask(rng.pick(keys), method, path, body, answer, rng.chance(1, 8), **query)
            if rng.chance(1, 12):
                script.report(rng.pick(names))
        add("mixed requests", script.report(*names))
    return found


def difference(got, want):
    if not isinstance(got, dict) or "raised" in got:
        return f"raises {str(got)[:160]}"
    for name, value in want.items():
        have = got.get(name)
        if name == "exposed":
            missing = {*HEADERS, "retry-after", "x-request-id"} - set(have or [])
            if missing:
                return f"Access-Control-Expose-Headers lacks {', '.join(sorted(missing))}"
        elif have != value:
            return f"{name} is {str(have)[:160]}, expected {str(value)[:160]}"
    if "code" in want and (got.get("body") != ["message", "request_id"] or not got.get("same_id")):
        return "the error in the body has no message, or not the request's id as request_id"
    for name in (*HEADERS, "retry-after"):
        if name in got and name not in want:
            return f"has the header {name} ({got[name]}), expected none"
    return ""


def verdict(work):
    passcheck, fixturegen = beside("passcheck"), beside("fixturegen")
    for name in ("config/customers.json", "config/routes.json"):
        if passcheck.answer(work, name) != passcheck.answer(HERE / "repo", name):
            return f"{name} was changed"
    shipped = sorted((HERE / "repo" / "tests").glob("test_*.py"))
    assert len(shipped) >= 8
    for path in [HERE / "repo" / "docs" / "rate-limits.md", *shipped]:
        name = path.relative_to(HERE / "repo").as_posix()
        try:
            same = (work / name).read_bytes() == path.read_bytes()
        except OSError:
            same = False
        if not same:
            return f"{name} was changed or removed"
    todo = scenarios(fixturegen.Rng(20270114))
    got = passcheck.probe(work, HERE / "probe.py", {"scenarios": [[{k: v for k, v in s.items() if k != "key"} for s in steps]
                                                                 for _, steps in todo]}, timeout=90)
    got = got.get("scenarios") if isinstance(got, dict) else None
    if not isinstance(got, list) or len(got) != len(todo):
        return "the gateway can't be run, or takes more than 90 seconds for the check's requests"
    wrong, count = {}, {}
    for (topic, steps), answers in zip(todo, got):
        count[topic] = count.get(topic, 0) + 1
        model = Model()
        for n, (step, have) in enumerate(zip(steps, answers), 1):
            text = difference(have, model.answer(step))
            if text:
                what = f"report of {step['report']}" if "report" in step else f"{step['method']} {step['path']} with {step['key']}"
                wrong.setdefault(topic, []).append(f"step {n}, {what}, {step['at'] - steps[0]['at']} ms after the first: {text}")
                break
    if wrong:
        sums = ", ".join(f"{topic} {len(texts)} of {count[topic]}" for topic, texts in wrong.items())
        return f"scenarios that differ: {sums}; {next(iter(wrong))}: {next(iter(wrong.values()))[0]}"[:900]
    commands = [["routes"], ["report", "cust_dovetree"], ["replay", "examples/morning.jsonl", "--report", "cust_dovetree"]]
    shows = ["/v1/geocode/batch", '"limits"', '"limits"']
    if not (work / "tests" / "test_limits.py").is_file():
        return "tests/test_limits.py is missing"
    got = passcheck.probe(work, HERE / "probe.py", {"commands": commands, "tests": [*map(str, shipped), "tests.test_limits"]},
                          timeout=90)
    if not isinstance(got, dict):
        return "the commands and the tests can't be run"
    for argv, text, have in zip(commands, shows, got["commands"]):
        if have[0] != 0 or text not in have[1]:
            return f"the command {' '.join(argv)!r} doesn't work: {str(have[0])[:200]}"
    if any(got["tests"][:-1]):
        return f"a shipped test fails: {next(t for t in got['tests'] if t)}"
    if got["tests"][-1]:
        return f"tests/test_limits.py fails: {got['tests'][-1]}"
    got = passcheck.probe(work, HERE / "probe.py", {"tests": ["tests"]}, timeout=90)
    if not isinstance(got, dict) or got["tests"][0]:
        return f"not all tests pass: {got['tests'][0] if isinstance(got, dict) else 'they do not come to an end'}"
    with tempfile.TemporaryDirectory() as folder:
        old = Path(folder) / "old"
        shutil.copytree(HERE / "repo", old, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(work / "tests" / "test_limits.py", old / "tests" / "test_limits.py")
        # A test that asks until it is refused never ends there. It tests something, so that is fine.
        if passcheck.probe(old, HERE / "probe.py", {"tests": ["tests.test_limits"]}, timeout=5) == {"tests": [None]}:
            return "tests/test_limits.py also passes on the gateway without limits, so it doesn't test them"
    return ""


if __name__ != "limits_key":  # generate.py loads the key under that name
    reason = verdict(Path(sys.argv[1]))
    beside("passcheck").finish(not reason, reason)
