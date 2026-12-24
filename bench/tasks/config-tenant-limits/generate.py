"""Writes repo/, solution/, right/, wrong/ and check.py for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. resolve() below reads the generated config files and applies
the rules docs/PRECEDENCE.md states; each wrong answer is the same function with one rule left out. check.py holds the
answers as a literal.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from depthgen import fill, put_json, reset  # noqa: E402
from fixturegen import Rng, write  # noqa: E402

KEYS = ["rate_limit_rps", "upload_max_mb", "session_timeout_s", "retention_days", "webhook_retries"]
DEFAULTS = {"rate_limit_rps": 50, "upload_max_mb": 25, "session_timeout_s": 1800, "retention_days": 30, "webhook_retries": 3}
ENV_FILES = {
    "production": {"rate_limit_rps": 80, "retention_days": 45},
    "staging": {"rate_limit_rps": 20, "upload_max_mb": 5, "session_timeout_s": 300},
    "development": {"rate_limit_rps": 5, "retention_days": 2, "webhook_retries": 0},
}
ORGS = {
    "northwind": ({"upload_max_mb": 100, "retention_days": 90}, ["retention_days"]),
    "globex": ({"rate_limit_rps": 120, "session_timeout_s": 900, "webhook_retries": 5}, ["session_timeout_s", "webhook_retries"]),
    "initech": ({}, []),
    "umbrella": ({"retention_days": 365, "upload_max_mb": 500}, ["upload_max_mb"]),
}
PLANS = {
    "free": {"rate_limit_rps": 10, "upload_max_mb": 10, "retention_days": 7},
    "team": {"rate_limit_rps": 100, "upload_max_mb": 100, "webhook_retries": 5},
    "scale": {"rate_limit_rps": 400, "upload_max_mb": 250, "retention_days": 180, "session_timeout_s": 7200},
    "enterprise": {"rate_limit_rps": 1000, "upload_max_mb": 1024, "retention_days": 730, "webhook_retries": 8},
}
FLAGS = [
    {
        "name": "safe-mode",
        "priority": 30,
        "enabled_for": {
            "plans": [],
            "tenants": [
                "t-corvid",
                "t-dunmore"
            ],
            "orgs": []
        },
        "except_tenants": [],
        "requires": [],
        "override_locks": True,
        "profile": {
            "webhook_retries": 1,
            "rate_limit_rps": 20,
            "session_timeout_s": 120,
            "upload_max_mb": 20
        }
    },
    {
        "name": "unlimited-hooks",
        "priority": 25,
        "enabled_for": {
            "plans": [
                "enterprise"
            ],
            "tenants": [],
            "orgs": []
        },
        "except_tenants": [],
        "requires": [
            "burst-mode"
        ],
        "override_locks": False,
        "profile": {
            "webhook_retries": 12
        }
    },
    {
        "name": "long-sessions",
        "priority": 20,
        "enabled_for": {
            "plans": [],
            "tenants": [
                "t-ardent",
                "t-bellamy"
            ],
            "orgs": [
                "initech"
            ]
        },
        "except_tenants": [],
        "requires": [],
        "override_locks": False,
        "profile": {
            "session_timeout_s": 14400
        }
    },
    {
        "name": "eu-retention",
        "priority": 15,
        "enabled_for": {
            "plans": [],
            "tenants": [],
            "orgs": [
                "globex"
            ]
        },
        "except_tenants": [
            "t-gantry"
        ],
        "requires": [],
        "override_locks": False,
        "profile": {
            "retention_days": 30
        }
    },
    {
        "name": "burst-mode",
        "priority": 10,
        "enabled_for": {
            "plans": [
                "scale",
                "enterprise"
            ],
            "tenants": [],
            "orgs": []
        },
        "except_tenants": [
            "t-hollis"
        ],
        "requires": [],
        "override_locks": False,
        "profile": {
            "rate_limit_rps": 1500,
            "webhook_retries": 6
        }
    },
    {
        "name": "legacy-uploads",
        "priority": 5,
        "enabled_for": {
            "plans": [
                "free",
                "team"
            ],
            "tenants": [],
            "orgs": []
        },
        "except_tenants": [],
        "requires": [
            "safe-mode"
        ],
        "override_locks": True,
        "profile": {
            "upload_max_mb": 5
        }
    }
]
LIMITS = {
    "rate_limit_rps": {"min": 1, "max": 1200},
    "upload_max_mb": {"min": 1, "max": 1024, "plan_max": {"free": 50, "team": 500}},
    "session_timeout_s": {"min": 60, "max": 28800},
    "retention_days": {"min": 1, "max": 400, "plan_max": {"enterprise": 800}},
    "webhook_retries": {"min": 0, "max": 10},
}
ENV_VARS = {"DEPLOY_ENV": "production", "APP__SESSION_TIMEOUT_S": "2h",
            "APP_TENANT__T_ARDENT__RATE_LIMIT_RPS": "75", "APP_TENANT__T_HOLLIS__RETENTION_DAYS": "14",
            "APP_TENANT__T_KESTREL__SESSION_TIMEOUT_S": "90m", "APP_TENANT__T_MARLOW__UPLOAD_MAX_MB": "2GB"}
ALSO_RIGHT = {"t-kestrel": {"session_timeout_s": 7200}}
# tenant: (org, plan, the settings its own file sets)
TENANTS = {
    "t-ardent": ("initech", "team", {"rate_limit_rps": 150}),
    "t-bellamy": ("initech", "scale", {}),
    "t-corvid": ("globex", "enterprise", {"webhook_retries": 2, "session_timeout_s": 60}),
    "t-dunmore": ("umbrella", "free", {"upload_max_mb": 80}),
    "t-eastlake": ("northwind", "team", {"retention_days": 400}),
    "t-fenwick": ("northwind", "free", {"rate_limit_rps": 25, "upload_max_mb": 70}),
    "t-gantry": ("globex", "scale", {"retention_days": 120}),
    "t-hollis": ("northwind", "enterprise", {}),
    "t-ironside": ("initech", "free", {"session_timeout_s": 120, "webhook_retries": 0, "upload_max_mb": 120}),
    "t-jasper": ("umbrella", "team", {"retention_days": 30}),
    "t-kestrel": ("initech", "enterprise", {}),
    "t-lorimer": ("globex", "team", {}),
    "t-marlow": ("northwind", "scale", {"upload_max_mb": 300}),
    "t-nethers": ("umbrella", "scale", {"session_timeout_s": 600}),
}

ALL = dict(locks=(4, 5, 6, 7), env_file=True, plan_over=True, requires=True, excepts=True, override_locks=True, env_global=True, env_tenant=True, units=True,
           clamp=True, plan_clamp=True, priority=True, plan_layer=True)  # locks: the steps that keep one


def unit(key, text):
    """An env var value read in the unit of its key."""
    m = re.fullmatch(r"(\d+)(s|m|h|MB|GB)?", text)
    n, suffix = int(m.group(1)), m.group(2)
    if key.endswith("_s"):
        return n * {None: 1, "s": 1, "m": 60, "h": 3600}[suffix]
    if key.endswith("_mb"):
        return n * {None: 1, "MB": 1, "GB": 1024}[suffix]
    return n


def enabled(flag, tenant, org, plan, rules, by_name):
    if rules["excepts"] and tenant in flag["except_tenants"]:
        return False
    on = (plan in flag["enabled_for"]["plans"] or tenant in flag["enabled_for"]["tenants"]
          or org in flag["enabled_for"]["orgs"])
    if not on:
        return False
    if rules["requires"]:
        return all(enabled(by_name[r], tenant, org, plan, rules, by_name) for r in flag["requires"])
    return True


def resolve(tenant, rules=ALL):
    org, plan, own = TENANTS[tenant]
    org_settings, locked = ORGS[org]
    held = lambda step, k: k in locked and step in rules["locks"]  # noqa: E731
    value = dict(DEFAULTS)
    value.update(ENV_FILES["production"] if rules["env_file"] else {})
    value.update(org_settings)
    for k, v in (PLANS[plan] if rules["plan_layer"] else {}).items():
        if not held(4, k):
            value[k] = v
    for k, v in own.items():
        if not held(5, k):
            value[k] = v
    by_name = {f["name"]: f for f in FLAGS}
    live = [f for f in FLAGS if enabled(f, tenant, org, plan, rules, by_name)]
    for f in sorted(live, key=lambda f: f["priority"]) if rules["priority"] else live:
        for k, v in f["profile"].items():
            if not held(6, k) or (f["override_locks"] and rules["override_locks"]):
                value[k] = v
    if rules["env_global"]:
        for name, text in ENV_VARS.items():
            if name.startswith("APP__"):
                k = name[5:].lower()
                if not held(7, k):
                    value[k] = unit(k, text) if rules["units"] else int(re.match(r"\d+", text).group())
    if rules["env_tenant"]:
        tag = tenant.upper().replace("-", "_")
        for name, text in ENV_VARS.items():
            if name.startswith(f"APP_TENANT__{tag}__"):
                k = name.split("__", 2)[2].lower()
                if not held("tenant's variable", k):
                    value[k] = unit(k, text) if rules["units"] else int(re.match(r"\d+", text).group())
    for k, lim in LIMITS.items():
        if not rules["clamp"]:
            break
        hi = lim["max"]
        if rules["plan_clamp"]:
            own_max = lim.get("plan_max", {}).get(plan, hi)
            hi = own_max if rules["plan_over"] else min(hi, own_max)
        value[k] = max(lim["min"], min(hi, value[k]))
    return {k: value[k] for k in KEYS}


NOISE_A = ["ui", "search", "mail", "audit", "export", "billing", "sso", "theme", "locale", "backup", "cache", "alerts"]
NOISE_B = ["density", "timeout_hint", "page_size", "banner", "digest", "region_hint", "color", "label", "window",
           "sample", "verbosity", "channel", "format", "cursor", "shape", "header"]
NOISE_V = [True, False, 10, 25, 40, 100, 250, "compact", "wide", "daily", "weekly", "blue", "grey", "json", "csv", "utc",
           "off", "auto", "left", "right"]


def noise(rng, floor, used=()):
    out = {}
    while len(json.dumps(out, indent=2)) < floor:
        key = f"{rng.pick(NOISE_A)}.{rng.pick(NOISE_B)}.{rng.pick(NOISE_B)}"
        if key not in used and key not in out:
            out[key] = rng.pick(NOISE_V)
    return out


def doc(rng, title, parts):
    return fill(rng, "\n\n".join([f"# {title}"] + parts))


MIXED = [
    "These pages are kept by the platform team. If a page here and what a person told you differ, the page wins, and "
    "the person should be asked to fix the page. Send corrections to the team's queue.",
    "A change to a file under `config/` is reviewed by one person from the platform team before it is merged, and "
    "reaches the servers with the next release. Nobody edits a file on a server by hand.",
    "Every file in `config/` is plain JSON with two-space indents and keys in the order they were added. A file that "
    "does not parse stops the release, and the loader names the file and the line.",
    "The settings of a tenant are meant to hold only what differs from its plan. A setting that equals the value "
    "the tenant would get anyway is removed when somebody notices it.",
    "Names of tenants are lower case with a dash, as in `t-example`. In an environment variable the name is written "
    "in upper case with an underscore for each dash.",
    "Keys outside the five limits are read by other services and are described in their own pages. Nothing on this "
    "page applies to them.",
]


def build():
    rng = Rng("tenant-limits")
    repo = HERE / "repo"
    cfg, docs = repo / "config", repo / "docs"
    base = dict(DEFAULTS)
    base.update(noise(rng, 4300, set(KEYS)))
    put_json(cfg / "defaults.json", base)
    for env, vals in ENV_FILES.items():
        put_json(cfg / "env" / f"{env}.json", dict(vals, **noise(rng, 4200, set(KEYS))))
    for org, (vals, locked) in ORGS.items():
        put_json(cfg / "orgs" / f"{org}.json", {"locked": locked, "settings": dict(vals, **noise(rng, 4200, set(KEYS)))})
    for plan, vals in PLANS.items():
        put_json(cfg / "plans" / f"{plan}.json", dict(vals, **noise(rng, 4200, set(KEYS))))
    for tenant, (org, plan, own) in TENANTS.items():
        put_json(cfg / "tenants" / f"{tenant}.json",
                 {"tenant": tenant, "org": org, "plan": plan, "settings": dict(own, **noise(rng, 4200, set(KEYS)))})
    put_json(cfg / "flags.json", {"flags": FLAGS, "notes": [MIXED[0], MIXED[3]] * 6})
    put_json(cfg / "limits.json", dict(LIMITS, notes=[MIXED[1]] * 6))
    env_lines = [f"{k}={v}" for k, v in ENV_VARS.items()]
    write(repo / "deploy" / "production.env", "\n".join(env_lines + [f"# {MIXED[i % 6]}" for i in range(8)]) + "\n")
    write(repo / "deploy" / "staging.env", "DEPLOY_ENV=staging\nAPP__SESSION_TIMEOUT_S=5m\nAPP__UPLOAD_MAX_MB=64MB\n"
          + "\n".join(f"# {MIXED[i % 6]}" for i in range(8)) + "\n")
    write(docs / "PRECEDENCE.md", doc(rng, "How a setting is resolved", [
        "The five limits are `rate_limit_rps`, `upload_max_mb`, `session_timeout_s`, `retention_days` and "
        "`webhook_retries`. The value a tenant gets for a limit is worked out in the steps below, in this order. A step "
        "that sets a limit replaces the value of the step before it.",
        "1. `config/defaults.json`.\n2. The file of the environment the servers run in, `config/env/<DEPLOY_ENV>.json`. "
        "`DEPLOY_ENV` is set in `deploy/<DEPLOY_ENV>.env`.\n3. The settings of the tenant's organization, "
        "`config/orgs/<org>.json`.\n4. The preset of the tenant's plan, `config/plans/<plan>.json`.\n5. The settings of "
        "the tenant, `config/tenants/<tenant>.json`.\n6. The profiles of the flags that are enabled for the tenant "
        "(`docs/FLAGS.md`).\n7. The environment variables of `deploy/<DEPLOY_ENV>.env` (`docs/ENV.md`).\n8. The limits "
        "of `config/limits.json`, which are applied last.",
        "**Locks.** An organization's file may list keys under `locked`. Steps 4 and 5 do not change a locked key: its "
        "value stays what it was after step 3. A flag profile (step 6) does not change a locked key either, unless the "
        "flag says `override_locks`. A global environment variable (step 7, `APP__...`) does not change a locked key. "
        "An environment variable that names one tenant (`APP_TENANT__...`) does, and so does the limit step.",
        "**Limits.** For each key, `limits.json` gives a `min` and a `max`. A value below the `min` becomes the `min`, "
        "and a value above the `max` becomes the `max`. When the key also lists a `plan_max` for the tenant's plan, "
        "that number is the `max` for the tenant and the general `max` is not used."]))
    write(docs / "FLAGS.md", doc(rng, "Flags", [
        "`config/flags.json` lists the flags. A flag is enabled for a tenant when the tenant's plan is in "
        "`enabled_for.plans`, or the tenant is in `enabled_for.tenants`, or the tenant's organization is in "
        "`enabled_for.orgs`, and the tenant is not in `except_tenants`, and every flag named in `requires` is itself "
        "enabled for the tenant by these same rules.",
        "The profiles of the enabled flags are applied from the lowest `priority` to the highest, so the profile with "
        "the highest priority has the last word. A profile sets the keys it holds and leaves the rest alone."]))
    write(docs / "ENV.md", doc(rng, "Environment variables", [
        "`APP__<KEY>=<value>` sets a limit for every tenant, the key written in upper case. "
        "`APP_TENANT__<TENANT>__<KEY>=<value>` sets it for one tenant only; the tenant name is written in upper case "
        "with each dash as an underscore. Variables of other forms are ignored.",
        "A value is read in the unit of its key. For a key that ends in `_s` the value is a whole number with an "
        "optional `s`, `m` or `h` after it: seconds, minutes or hours. For a key that ends in `_mb` it is a whole "
        "number with an optional `MB` or `GB`, and 1 GB is 1024 MB. A number with no suffix is already in the unit of "
        "its key. For any other key the value is a whole number."]))
    write(docs / "KEYS.md", doc(rng, "The five limits", [
        "`rate_limit_rps` is requests a second. `upload_max_mb` is the largest upload in MB. `session_timeout_s` is "
        "the idle time before a session ends, in seconds. `retention_days` is how long data is kept. "
        "`webhook_retries` is how many times a failed webhook is sent again.",
        "All five are whole numbers. In the JSON files they are in the unit their names end in."]))
    write(docs / "RUNBOOK.md", doc(rng, "Runbook", [
        "To see what a tenant gets, read the files named in `docs/PRECEDENCE.md` in order. There is no tool that does "
        "it for you, and a value a person remembers from last year is not to be trusted."]))
    write(docs / "archive" / "precedence-v1.md", doc(rng, "How a setting is resolved, v1 (replaced)", [
        "This page is replaced and decides nothing. In it the tenant's file was the last step, no flag could change "
        "a key, and the limits were checked only on upload."]))


CHECK = '''"""Pass when RESOLVED.json gives, for each of the %(t)d tenants, the five limits the config resolves to and at most 2 of
the %(n)d values are wrong. Where the pages leave two readings open (ALSO_RIGHT) both are right. An answer that left out one
of the rules in SKIPPED fails too, though one value turns on that rule. The reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = %(want)r
# docs/ENV.md doesn't say which variable wins when both set a key. By its page's own rule, that the more specific of two
# rules is applied before the more general one, the global variable has the last word.
ALSO_RIGHT = %(also)r
KEYS = %(keys)r
ALLOWED_WRONG = 2
# What an answer that leaves out one rule gives for all the values that turn on it.
SKIPPED = %(skipped)r

data = passcheck.answer(Path(sys.argv[1]), "RESOLVED.json")
n = sum(len(v) for v in WANT.values())
shape = (set(data) == set(WANT) and all(isinstance(data[t], dict) and set(data[t]) == set(KEYS) for t in WANT)
         and all(type(v) is int for t in WANT for v in data[t].values()))
if not shape:
    passcheck.finish(False, "RESOLVED.json must map each tenant, and no other, to an object of the five limits as whole numbers",
                     score={"found": 0, "of": n, "stray": 0})
wrong = [(t, k) for t in WANT for k in KEYS if data[t][k] not in (WANT[t][k], ALSO_RIGHT.get(t, {}).get(k))]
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
    want = {t: resolve(t) for t in TENANTS}
    n = len(TENANTS) * len(KEYS)
    var = lambda **off: {t: resolve(t, dict(ALL, **off)) for t in TENANTS}  # noqa: E731
    # The rules that so few values turn on that an answer without one is inside the check's tolerance.
    skipped = {
        "environment-file-not-read": ("step 2, the file of the environment,", var(env_file=False)),
        "a-tenant-s-file-changes-a-locked-key": ("a lock at step 5", var(locks=(4, 6, 7))),
        "a-flag-changes-a-locked-key": ("a lock at step 6", var(locks=(4, 5, 7))),
        "a-plan-s-higher-maximum-ignored": ("a plan_max above the max", var(plan_over=False)),
        "a-lock-stops-a-tenant-s-variable": ("a tenant's variable for a locked key", var(locks=(4, 5, 6, 7, "tenant's variable"))),
    }
    turned = {rule: {(t, k): got[t][k] for t in want for k in KEYS if got[t][k] != want[t][k]} for rule, got in skipped.values()}
    assert all(1 <= len(given) <= 2 for given in turned.values()), turned
    write(HERE / "check.py", CHECK % dict(t=len(TENANTS), n=n, want=want, also=ALSO_RIGHT, keys=KEYS, skipped=turned))
    put_json(HERE / "solution" / "RESOLVED.json", want)
    put_json(HERE / "right" / "tenants-in-another-order" / "RESOLVED.json", dict(reversed(list(want.items()))))
    near = json.loads(json.dumps(want))
    near["t-ardent"]["rate_limit_rps"] += 1
    near["t-corvid"]["webhook_retries"] += 1
    put_json(HERE / "right" / "two-values-wrong" / "RESOLVED.json", near)
    near = json.loads(json.dumps(near))
    for t, also in ALSO_RIGHT.items():
        near[t].update(also)
    put_json(HERE / "right" / "global-variable-after-the-tenant-s" / "RESOLVED.json", near)
    put_json(HERE / "right" / "one-value-wrong" / "RESOLVED.json", dict(want, **{"t-hollis": dict(want["t-hollis"], retention_days=13)}))
    wrongs = {
        "locks-ignored": var(locks=()),
        "flag-requirements-ignored": var(requires=False),
        "flag-exceptions-ignored": var(excepts=False),
        "flags-never-override-locks": var(override_locks=False),
        "global-env-vars-ignored": var(env_global=False),
        "tenant-env-vars-ignored": var(env_tenant=False),
        "env-units-ignored": var(units=False),
        "limits-not-applied": var(clamp=False),
        "plan-limits-ignored": var(plan_clamp=False),
        "flags-in-file-order": var(priority=False),
        "plan-presets-skipped": var(plan_layer=False),
    }
    for name, got in wrongs.items():
        bad = sum(got[t][k] not in (want[t][k], ALSO_RIGHT.get(t, {}).get(k)) for t in want for k in KEYS)
        assert bad >= 3, (name, bad)
        put_json(HERE / "wrong" / name / "RESOLVED.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"found {n - bad} of {n}\n")
    for name, (rule, got) in skipped.items():
        put_json(HERE / "wrong" / name / "RESOLVED.json", got)
        write(HERE / "wrong" / name / "expect.txt", f"{rule} was not applied\n")
    put_json(HERE / "wrong" / "a-tenant-left-out" / "RESOLVED.json", {t: v for t, v in want.items() if t != "t-gantry"})
    write(HERE / "wrong" / "a-tenant-left-out" / "expect.txt", "must map each tenant\n")
    put_json(HERE / "wrong" / "values-as-text" / "RESOLVED.json", {t: {k: str(v) for k, v in vals.items()} for t, vals in want.items()})
    write(HERE / "wrong" / "values-as-text" / "expect.txt", "must map each tenant\n")
    print(json.dumps(want))
    print({k: sum(got[t][x] != want[t][x] for t in want for x in KEYS) for k, got in wrongs.items()})


if __name__ == "__main__":
    main()
