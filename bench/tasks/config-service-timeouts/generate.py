"""Writes repo/, solution/, right/, wrong/ and check.py for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. resolve() below applies the rules docs/RESOLUTION.md states
to the generated config; each wrong answer is the same function with one rule left out. check.py holds the answers as a
literal.
"""
import fnmatch
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from depthgen import fill, put_json, reset  # noqa: E402
from fixturegen import Rng, write  # noqa: E402

TODAY = "2026-12-01"
KEYS = ["request_timeout_ms", "connect_timeout_ms", "max_retries", "pool_size"]
BASE = {"request_timeout_ms": 2000, "connect_timeout_ms": "=request_timeout_ms // 4", "max_retries": 2, "cpu_limit": 2,
        "pool_size": "=cpu_limit * 8"}
TIERS = {"gold": {"request_timeout_ms": 1500, "max_retries": 3, "cpu_limit": 4},
         "silver": {"cpu_limit": 2, "max_retries": 2},
         "bronze": {"request_timeout_ms": 5000, "max_retries": 1, "cpu_limit": 1}}
CAPS = {"pool_size": 48, "request_timeout_ms": 30000, "max_retries": 6}
PROD = {"connect_timeout_ms": "=request_timeout_ms // 5", "pool_size": "=cpu_limit * 6"}
REGIONS = {"us-east": {}, "eu-central": {"request_timeout_ms": 3000, "max_retries": 4},
           "ap-south": {"request_timeout_ms": 4500, "cpu_limit": 3}, "sa-east": {"max_retries": 5, "pool_size": 24}}
RULES = [
    {"match": "*-worker", "priority": 20, "only_regions": [], "set": {"request_timeout_ms": 10000, "cpu_limit": 6}},
    {"match": "*-api", "priority": 12, "only_regions": [], "set": {"request_timeout_ms": 1700}},
    {"match": "payments-*", "priority": 10, "only_regions": [], "set": {"request_timeout_ms": 1200, "max_retries": 1}},
    {"match": "payments-worker", "priority": 30, "only_regions": ["eu-central"], "set": {"max_retries": 5}},
    {"match": "search-*", "priority": 15, "only_regions": [], "set": {"pool_size": "=cpu_limit * 12"}},
]
# cluster: (region, settings, per-service settings, pins)
CLUSTERS = {
    "us-east-1": ("us-east", {"cpu_limit": 8}, {"search-api": {"request_timeout_ms": 900}, "media-transcoder": {"max_retries": 4}}, []),
    "us-east-2": ("us-east", {}, {}, ["max_retries"]),
    "eu-central-1": ("eu-central", {"request_timeout_ms": 3500}, {"payments-api": {"max_retries": 2}}, []),
    "eu-central-2": ("eu-central", {"pool_size": 40}, {"catalog-api": {"request_timeout_ms": 2200}}, ["pool_size"]),
    "ap-south-1": ("ap-south", {"max_retries": 2}, {}, []),
    "ap-south-2": ("ap-south", {}, {"billing-worker": {"cpu_limit": 2}}, ["pool_size"]),
    "sa-east-1": ("sa-east", {"request_timeout_ms": 6000}, {"notify-worker": {"max_retries": 0}}, ["request_timeout_ms"]),
    "sa-east-2": ("sa-east", {}, {}, []),
}
SERVICES = {
    "payments-api": ("gold", {"max_retries": 4}), "payments-worker": ("silver", {}),
    "search-api": ("gold", {"request_timeout_ms": 700, "pool_size": 30}), "search-indexer": ("silver", {}),
    "billing-worker": ("bronze", {}), "billing-api": ("silver", {"cpu_limit": 3}),
    "auth-api": ("gold", {"connect_timeout_ms": 250}), "auth-worker": ("silver", {}),
    "media-transcoder": ("bronze", {"pool_size": 12}), "notify-worker": ("bronze", {}),
    "catalog-api": ("silver", {"pool_size": "=cpu_limit * 3"}), "reports-job": ("bronze", {"request_timeout_ms": 20000, "max_retries": 0}),
}
DEPLOY = {
    "payments-api": ["us-east-1", "eu-central-1", "sa-east-1"], "payments-worker": ["us-east-2", "eu-central-1", "eu-central-2", "us-east-1", "ap-south-2"],
    "search-api": ["us-east-1", "ap-south-1"], "search-indexer": ["eu-central-2", "ap-south-2"],
    "billing-worker": ["ap-south-2", "us-east-1"], "billing-api": ["sa-east-2", "ap-south-1", "sa-east-1"],
    "auth-api": ["us-east-2", "sa-east-2"], "auth-worker": ["eu-central-1", "sa-east-1"],
    "media-transcoder": ["us-east-1", "ap-south-1"], "notify-worker": ["sa-east-1"],
    "catalog-api": ["eu-central-2", "us-east-2"], "reports-job": ["ap-south-2"],
}
ROLLOUTS = [
    {"name": "fast-fail", "start": "2026-11-15", "end": "2026-12-15", "priority": 10, "clusters": ["us-east-1", "eu-central-1"],
     "services": ["payments-*"], "set": {"request_timeout_ms": 800}},
    {"name": "old-experiment", "start": "2026-09-01", "end": "2026-12-01", "priority": 30, "clusters": ["us-east-1", "us-east-2"],
     "services": ["*"], "set": {"max_retries": 0}},
    {"name": "big-pools", "start": "2026-12-01", "end": "2027-01-31", "priority": 20, "clusters": ["ap-south-1", "ap-south-2"],
     "services": ["*"], "set": {"pool_size": "=cpu_limit * 20"}},
    {"name": "starts-tomorrow", "start": "2026-12-02", "end": "2027-02-01", "priority": 40, "clusters": ["eu-central-2"],
     "services": ["*"], "set": {"max_retries": 6}},
    {"name": "sa-retry", "start": "2026-10-01", "end": "2027-03-01", "priority": 5, "clusters": ["sa-east-1", "sa-east-2"],
     "services": ["*-api"], "set": {"max_retries": 6, "request_timeout_ms": 9000}},
]

ALL = dict(tier=True, region=True, rules=True, rule_order=True, rule_regions=True, cluster_service=True, pins=True,
           service_pins=True, rollout_dates=True, rollout_pins=True, late=True, caps=True, rollouts=True, service_file=True)


def evaluate(text, values):
    expr = text[1:]
    return eval(re.sub(r"[a-z_]+", lambda m: str(values[m.group()]), expr), {"__builtins__": {}})  # noqa: S307


def apply(values, layer, early):
    for k, v in layer.items():
        values[k] = evaluate(v, values) if (early and isinstance(v, str)) else v


def resolve(service, cluster, rules=ALL):
    tier, own = SERVICES[service]
    region, c_set, c_services, pins = CLUSTERS[cluster]
    pinned = set(pins) if rules["pins"] else set()
    early = not rules["late"]
    v = {}
    layers = [BASE]
    if rules["tier"]:
        layers.append(TIERS[tier])
    layers.append(PROD)
    if rules["region"]:
        layers.append(REGIONS[region])
    if rules["rules"]:
        hit = [r for r in RULES if fnmatch.fnmatch(service, r["match"])
               and (not rules["rule_regions"] or not r["only_regions"] or region in r["only_regions"])]
        for r in (sorted(hit, key=lambda r: r["priority"]) if rules["rule_order"] else hit):
            layers.append(r["set"])
    layers.append(c_set)
    if rules["cluster_service"]:
        layers.append(c_services.get(service, {}))
    for layer in layers:
        apply(v, layer, early)
    if rules["service_file"]:
        apply(v, {k: x for k, x in own.items() if not (k in pinned and rules["service_pins"])}, early)
    if rules["rollouts"]:
        live = []
        for r in ROLLOUTS:
            inside = r["start"] <= TODAY < r["end"] if rules["rollout_dates"] else r["start"] <= TODAY <= r["end"]
            if inside and cluster in r["clusters"] and any(fnmatch.fnmatch(service, g) for g in r["services"]):
                live.append(r)
        for r in sorted(live, key=lambda r: r["priority"]):
            apply(v, {k: x for k, x in r["set"].items() if not (k in pinned and rules["rollout_pins"])}, early)
    for _ in range(4):
        for k, x in list(v.items()):
            if isinstance(x, str):
                try:
                    v[k] = evaluate(x, v)
                except (KeyError, TypeError):
                    pass
    if rules["caps"]:
        for k, cap in CAPS.items():
            v[k] = min(v[k], cap)
    return {k: v[k] for k in KEYS}


NOISE_A = ["tracing", "logging", "metrics", "tls", "dns", "mesh", "probe", "drain", "queue", "cache", "limits", "shadow"]
NOISE_B = ["interval_ms", "sample", "mode", "level", "window", "burst", "ttl_s", "depth", "label", "target", "order", "style"]
NOISE_V = [True, False, 5, 10, 25, 50, 100, "info", "warn", "round_robin", "random", "least_conn", "strict", "lax", "on", "off"]


def noise(rng, floor):
    out = {}
    while len(json.dumps(out, indent=2)) < floor:
        key = f"{rng.pick(NOISE_A)}_{rng.pick(NOISE_B)}_{rng.pick(NOISE_B)}"
        if key not in out and key not in BASE and key not in ("cpu_limit",):
            out[key] = rng.pick(NOISE_V)
    return out


MIXED = [
    "These pages are kept by the platform team. If a page here and what a person told you differ, the page wins, and "
    "the person should be asked to fix the page. Send corrections to the team's queue.",
    "A change to a file under `config/` is reviewed by one person from the platform team before it is merged, and "
    "reaches the clusters with the next deploy. Nobody edits a file on a cluster by hand.",
    "Every file in `config/` is plain JSON with two-space indents. A file that does not parse stops the deploy, and "
    "the loader names the file and the line.",
    "The settings of a service are meant to hold only what differs from its tier. A setting that equals the value the "
    "service would get anyway is removed when somebody notices it.",
    "Keys outside the four named in `docs/RESOLUTION.md` are read by other tools and are described in their own pages.",
    "Names of services and clusters are lower case with dashes. A cluster name ends in the number of the cluster "
    "within its region.",
]


def doc(rng, title, parts):
    return fill(rng, "\n\n".join([f"# {title}"] + parts))


def build():
    rng = Rng("service-timeouts")
    repo = HERE / "repo"
    cfg, docs = repo / "config", repo / "docs"
    put_json(cfg / "base.json", {"defaults": dict(BASE, **noise(rng, 4300)), "tiers": TIERS, "caps": CAPS})
    put_json(cfg / "envs" / "prod.json", dict(PROD, **noise(rng, 4200)))
    put_json(cfg / "envs" / "staging.json", dict({"request_timeout_ms": 400, "max_retries": 0}, **noise(rng, 4200)))
    for region, vals in REGIONS.items():
        put_json(cfg / "regions" / f"{region}.json", dict(vals, **noise(rng, 4200)))
    put_json(cfg / "rules.json", {"rules": RULES, "notes": MIXED[:4] * 3})
    for name, (region, c_set, c_services, pins) in CLUSTERS.items():
        put_json(cfg / "clusters" / f"{name}.json", {"cluster": name, "region": region, "pins": pins,
                                                      "settings": dict(c_set, **noise(rng, 4200)), "services": c_services})
    for name, (tier, own) in SERVICES.items():
        put_json(cfg / "services" / f"{name}.json", {"service": name, "tier": tier, "settings": dict(own, **noise(rng, 4200))})
    put_json(cfg / "rollouts.json", {"rollouts": ROLLOUTS, "notes": MIXED[:4] * 3})
    put_json(cfg / "deployments.json", {"deployments": DEPLOY, "notes": MIXED[:4] * 4})
    write(docs / "RESOLUTION.md", doc(rng, "How the settings of a service in a cluster are resolved", [
        "The four settings are `request_timeout_ms`, `connect_timeout_ms`, `max_retries` and `pool_size`. Work out the "
        "value for a service running in a cluster in the steps below, from the first to the last. A step that sets a "
        "key replaces the value the steps before it gave. `cpu_limit` is a setting like the others, and other settings "
        "may refer to it (`docs/TEMPLATES.md`).",
        "1. `defaults` in `config/base.json`.\n2. The preset for the tier of the service, `tiers.<tier>` in "
        "`config/base.json`; the tier is in the service's file.\n3. `config/envs/prod.json`. Every cluster here runs "
        "the prod environment.\n4. The region of the cluster, `config/regions/<region>.json`.\n5. The rules in "
        "`config/rules.json` whose `match` fits the name of the service (`*` stands for any run of characters) and "
        "whose `only_regions`, when it is not empty, holds the region of the cluster. They are applied from the lowest "
        "`priority` to the highest.\n6. `settings` in the cluster's file, and then, when the cluster's file has an "
        "entry for the service under `services`, that entry.\n7. `settings` in the service's file, except the keys "
        "listed in the cluster's `pins`: a pinned key keeps the value it had after step 6.\n8. The rollouts that are "
        "active (`docs/ROLLOUTS.md`), from the lowest `priority` to the highest. A rollout does not change a pinned "
        "key either.\n9. Computed values (`docs/TEMPLATES.md`).\n10. The caps in `config/base.json`: a value above its "
        "cap becomes the cap."]))
    write(docs / "TEMPLATES.md", doc(rng, "Computed values", [
        "A value written as a string that begins with `=` is computed, once all the steps up to 8 have been applied, "
        "from the final values of other settings. The text after the `=` is an expression of setting names, whole "
        "numbers and the operators `+`, `-`, `*` and `//` (division rounded down), with the usual order of "
        "operators. A name stands for the final value of that setting. A computed value may use another computed "
        "value; work from the ones that use no computed value.",
        "Example: when the final `cpu_limit` is 4 and `pool_size` is `=cpu_limit * 8`, the `pool_size` is 32."]))
    write(docs / "ROLLOUTS.md", doc(rng, "Rollouts", [
        "`config/rollouts.json` lists the rollouts. A rollout is active on a date when the date is on or after its "
        "`start` and before its `end`. Today, for every question about the config, is 2026-12-01. A rollout "
        "applies to a service in a cluster when the cluster is in its `clusters` and the name of the service fits one "
        "of its `services` (`*` stands for any run of characters). Its `set` gives the values it applies."]))
    write(docs / "GLOSSARY.md", doc(rng, "Words used here", [
        "A *cluster* is a group of machines in one region. A *service* runs in one or more clusters, as "
        "`config/deployments.json` says. A *pin* is a key that a cluster keeps from being changed by the file of a "
        "service or by a rollout."]))
    write(docs / "archive" / "resolution-v2.md", doc(rng, "How the settings are resolved, v2 (replaced)", [
        "This page is replaced and decides nothing. In it the service's file came before the cluster's, rollouts did "
        "not exist and computed values were worked out where they were written."]))


CHECK = '''"""Pass when EFFECTIVE.json gives, for each of the %(t)d service and cluster pairs, the four settings the config resolves to and
at most 2 of the %(n)d values are wrong. An answer that left out a rule in SKIPPED fails too, though one value turns on that
rule. The reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = %(want)r
KEYS = %(keys)r
ALLOWED_WRONG = 2
# What an answer that leaves out one rule gives for all the values that turn on it.
SKIPPED = %(skipped)r

data = passcheck.answer(Path(sys.argv[1]), "EFFECTIVE.json")
n = sum(len(v) for v in WANT.values())
shape = (set(data) == set(WANT) and all(isinstance(data[t], dict) and set(data[t]) == set(KEYS) for t in WANT)
         and all(type(v) is int for t in WANT for v in data[t].values()))
if not shape:
    passcheck.finish(False, "EFFECTIVE.json must map each pair, and no other, to an object of the four settings as whole numbers",
                     score={"found": 0, "of": n, "stray": 0})
wrong = [(t, k) for t in WANT for k in KEYS if data[t][k] != WANT[t][k]]
found = n - len(wrong)
first = wrong[0] if wrong else ("", "")
left_out = [rule for rule, given in SKIPPED.items() if all(data[t][k] == v for (t, k), v in given.items())]
if left_out and len(wrong) <= ALLOWED_WRONG:
    t, k = next(iter(SKIPPED[left_out[0]]))
    passcheck.finish(False, f"found {found} of {n}, but {' or '.join(left_out)} was not applied; {t} {k} is {data[t][k]}, expected {WANT[t][k]}",
                     score={"found": found, "of": n, "stray": 0})
passcheck.finish(len(wrong) <= ALLOWED_WRONG,
                 f"found {found} of {n}, {n - ALLOWED_WRONG} needed; {first[0]} {first[1]} is "
                 f"{data[first[0]][first[1]] if wrong else ''!r}, expected {WANT[first[0]][first[1]] if wrong else ''!r}",
                 score={"found": found, "of": n, "stray": 0})
'''


def main():
    reset(HERE / "repo", HERE / "solution", HERE / "right", HERE / "wrong")
    build()
    pairs = [f"{s}@{c}" for s, cs in DEPLOY.items() for c in cs]
    want = {p: resolve(*p.split("@")) for p in pairs}
    n = len(pairs) * len(KEYS)
    var = lambda **off: {p: resolve(*p.split("@"), dict(ALL, **off)) for p in pairs}  # noqa: E731
    # The rules that so few values turn on that an answer without one is inside the check's tolerance.
    skipped = {"a-service-s-file-changes-a-pinned-key": ("a pin at step 7", var(service_pins=False))}
    turned = {rule: {(p, k): got[p][k] for p in want for k in KEYS if got[p][k] != want[p][k]} for rule, got in skipped.values()}
    assert all(1 <= len(given) <= 2 for given in turned.values()), turned
    write(HERE / "check.py", CHECK % dict(t=len(pairs), n=n, want=want, keys=KEYS, skipped=turned))
    put_json(HERE / "solution" / "EFFECTIVE.json", want)
    put_json(HERE / "right" / "pairs-in-another-order" / "EFFECTIVE.json", dict(reversed(list(want.items()))))
    near = json.loads(json.dumps(want))
    near[pairs[0]]["max_retries"] += 1
    near[pairs[3]]["pool_size"] += 1
    put_json(HERE / "right" / "two-values-wrong" / "EFFECTIVE.json", near)
    wrongs = {
        "tier-presets-skipped": var(tier=False),
        "region-files-skipped": var(region=False),
        "rules-skipped": var(rules=False),
        "rules-in-file-order": var(rule_order=False),
        "rule-regions-ignored": var(rule_regions=False),
        "cluster-service-entries-ignored": var(cluster_service=False),
        "pins-ignored": var(pins=False),
        "rollout-end-date-inclusive": var(rollout_dates=False),
        "rollouts-change-pinned-keys": var(rollout_pins=False),
        "rollouts-skipped": var(rollouts=False),
        "computed-values-worked-out-where-written": var(late=False),
        "caps-ignored": var(caps=False),
        "service-files-ignored": var(service_file=False),
    }
    for name, got in wrongs.items():
        bad = sum(got[p][k] != want[p][k] for p in want for k in KEYS)
        assert bad >= 3, (name, bad)
        put_json(HERE / "wrong" / name / "EFFECTIVE.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"found {n - bad} of {n}\n")
    for name, (rule, got) in skipped.items():
        put_json(HERE / "wrong" / name / "EFFECTIVE.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"{rule} was not applied\n")
    put_json(HERE / "wrong" / "a-pair-left-out" / "EFFECTIVE.json", {p: v for p, v in want.items() if p != pairs[4]})
    write(HERE / "wrong" / "a-pair-left-out" / "expect.txt", "must map each pair\n")
    put_json(HERE / "wrong" / "values-as-text" / "EFFECTIVE.json", {p: {k: str(x) for k, x in v.items()} for p, v in want.items()})
    write(HERE / "wrong" / "values-as-text" / "expect.txt", "must map each pair\n")
    print(len(pairs), {k: sum(got[p][x] != want[p][x] for p in want for x in KEYS) for k, got in wrongs.items()})


if __name__ == "__main__":
    main()
