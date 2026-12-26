"""Pass when the six jobs run on config v2 as docs/config-v2-migration.md says:

- in development, staging and production, their JSON files give the settings that were in force on v1,
- they give what they gave on v1 with those files, and the right thing with v2 files that they have never seen,
- a file with a key missing or a key too many stops them in load(),
- the v1 files are gone, and what the guide keeps is as it was,
- the shipped tests are there and pass, and so do those that the work adds.

cases.json holds the settings, the calls and what they must give. make_cases.py writes it.
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = HERE / "repo"
JOBS = ("rates", "sorting", "notices", "intake", "retention", "billing")
ENVS = ("development", "staging", "production")
UNITS = {"ms": 1, "s": 1000, "m": 60000, "h": 3600000, "d": 86400000}
KEPT = ("config/billing/base.ini", "config/billing/staging.ini", "config/billing/production.ini", "tools/month_end.py",
        "confkit/v2.py", "jobs/tracking.py", "config/tracking/base.json", "config/tracking/staging.json",
        "config/tracking/production.json")
GONE = ["confkit/v1.py", "config/defaults.ini"] + [
    f"config/{job}/{name}.ini" for job in JOBS if job != "billing" for name in ("base", "staging", "production")]
MONEY = {("quote", "total"), ("invoice", "net"), ("invoice", "vat"), ("invoice", "total"), ("late_fee", None)}

# The key list of docs/config-v2-keys.md. "*" is a name that is data, "[]" an item of an array, "?" a key that a rule
# may lack, "|" a key that may be "unlimited".
KEYS = {
    "rates": {"pricing.currency": "text", "pricing.base_charge_pence": "int", "pricing.minimum_charge_pence": "int",
              "pricing.maximum_charge_pence": "int|", "pricing.per_kg": "decimal", "pricing.weight_step_kg": "decimal",
              "pricing.fuel_surcharge_bp": "int", "pricing.rounding": "text", "volumetric.divisor": "int",
              "zones.*": "decimal", "extras_pence.*": "int", "accounts_bp.*": "int"},
    "sorting": {"belt.default_chute": "int", "belt.overflow_chute": "int", "belt.wave": "duration",
                "belt.changeover": "duration", "capacity.*": "int|", "rules[].chute": "int", "rules[].zones": "set?",
                "rules[].services": "set?", "rules[].min_kg": "decimal?", "rules[].max_kg": "decimal?"},
    "notices": {"http.timeout": "duration", "http.user_agent": "text", "mail.host": "text", "mail.port": "int",
                "mail.from": "text", "mail.password": "text", "sms.sender": "text", "sms.token": "text",
                "sms.max_length": "int", "retry.attempts": "int", "retry.backoff": "duration", "retry.factor": "int",
                "retry.ceiling": "duration|", "quiet.from": "clock", "quiet.until": "clock", "subjects.*": "text",
                "templates.*": "text"},
    "intake": {"limits.max_size_bytes": "int", "limits.max_lines": "int|", "limits.max_weight_kg": "decimal",
               "limits.min_weight_kg": "decimal", "columns": "list", "carriers.*": "text", "repeats.window": "duration",
               "collection.cutoff": "clock", "calendar.closed": "set", "calendar.weekend": "set"},
    "retention": {"keep.*": "duration|", "purge.grace": "duration", "purge.batch": "int", "purge.pause": "duration",
                  "purge.max_per_night": "int|", "purge.start": "clock", "archive.after": "duration",
                  "held_accounts": "set"},
    "billing": {"invoice.prefix": "text", "invoice.digits": "int", "invoice.due": "duration",
                "invoice.smallest_pence": "int", "vat_bp.*": "int", "discounts[].from_pence": "int",
                "discounts[].discount_bp": "int", "late_fee.grace": "duration", "late_fee.period": "duration",
                "late_fee.fixed_pence": "int", "late_fee.percent_bp": "int", "late_fee.maximum_pence": "int|",
                "calendar.closed": "set", "calendar.weekend": "set"},
}


def plain(kind, value):
    """`value` in the one form that the check compares, or None when it isn't of its type."""
    if kind.endswith("|") and value == "unlimited":
        return "unlimited"
    kind = kind.rstrip("|?")
    if kind == "int":
        return value if type(value) is int else None
    if kind in ("list", "set"):
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            return None
        return sorted(set(value)) if kind == "set" else value
    if not isinstance(value, str):
        return None
    if kind == "decimal":
        try:
            return format(Decimal(value).normalize(), "f")
        except InvalidOperation:
            return None
    if kind == "duration":
        match = re.fullmatch(r"([0-9]+)(ms|s|m|h|d)", value)
        return int(match.group(1)) * UNITS[match.group(2)] if match else None
    if kind == "clock":
        match = re.fullmatch(r"([0-9]{1,2}):([0-9]{2})", value)
        return f"{int(match.group(1)):02d}:{match.group(2)}" if match else None
    return value


def flat(node, path=""):
    """[(path, value)] of the leaves. An empty object is a leaf, a list of texts too, and a list of objects isn't."""
    if isinstance(node, dict) and node:
        for key, value in node.items():
            yield from flat(value, f"{path}.{key}" if path else key)
    elif isinstance(node, list) and node and all(isinstance(item, dict) for item in node):
        for n, item in enumerate(node):
            yield from flat(item, f"{path}[{n}]")
    else:
        yield path, node


def settings(job, data):
    """What the merged files of a job say, as {path: plain value}, and what is wrong with them."""
    found, faults = {}, []
    for path, value in flat(data):
        general = re.sub(r"\[[0-9]+\]", "[]", path)
        kind = KEYS[job].get(general) or KEYS[job].get(general.split(".")[0] + ".*")
        if kind is None or value is None:
            faults.append(f"{path} isn't in the key list" if value is not None else f"{path} is null")
            continue
        found[path] = plain(kind, value)
        if found[path] is None:
            faults.append(f"{path} is {json.dumps(value)[:60]}, not of its type")
    return found, faults


def config_faults(work, wanted, environ):
    sys.path.insert(0, str(SHIPPED))
    try:
        from confkit import v2
    finally:
        sys.path.remove(str(SHIPPED))
    faults = []
    for job in JOBS:
        for env in ENVS:
            where = f"config/{job} in {env}"
            try:
                data = v2.load(job, env, work / "config", environ)._data
            except (v2.ConfigError, OSError, RecursionError) as error:
                faults.append(f"{where}: {str(error).replace(str(work), '')[:160]}")
                continue
            found, wrong = settings(job, data)
            faults += [f"{where}: {fault}" for fault in wrong]
            want = wanted[job][env]
            for path in sorted(set(want) | set(found)):
                if path not in found:
                    faults.append(f"{where}: {path} is missing")
                elif path not in want:
                    if found[path] is not None:
                        faults.append(f"{where}: {path} isn't in force on v1")
                elif found[path] is not None and found[path] != want[path]:
                    faults.append(f"{where}: {path} is {found[path]!r}, on v1 it was {want[path]!r}"[:240])
    return faults


def number(value):
    if isinstance(value, dict) and len(value) == 1 and set(value) <= {"$number", "$decimal"}:
        return Decimal(next(iter(value.values())))
    return None


def same(got, want, method, field=None):
    amount = number(want)
    if amount is not None:
        have = number(got)
        if have is None or not have.is_finite() or abs(have - amount) > Decimal("1e-6"):
            return False
        return (method, field) not in MONEY or "$decimal" in got
    if isinstance(want, dict):
        return isinstance(got, dict) and set(got) == set(want) and all(
            same(got[key], want[key], method, key) for key in want)
    if isinstance(want, list):
        return isinstance(got, list) and len(got) == len(want) and all(
            same(a, b, method, field) for a, b in zip(got, want))
    return got == want and type(got) is type(want)


def outcome_differs(got, want, method=None):
    if "raises" in want:
        # The name of the error that a caller catches is what counts.
        return "raises" not in got or want["raises"] not in got["raises"]
    return "gives" not in got or not same(got["gives"], want["gives"], method)


def show(outcome):
    if "raises" in outcome:
        raised = outcome["raises"]
        return "raises " + (raised if isinstance(raised, str) else f"{raised[0]}: {outcome.get('text', '')}")[:140]
    return json.dumps(outcome["gives"])[:160]


def run_faults(work, spec, folder):
    cases = []
    for name, files in spec["configs"].items():
        for path, data in files.items():
            to = folder / name / path
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_text(json.dumps(data), encoding="utf-8")
    for case in spec["cases"]:
        root = str(folder / case["config"]) if case["config"] else None
        cases.append({"job": case["job"], "env": case["env"], "root": root, "environ": spec["environ"],
                      "calls": case["calls"]})
    results = passcheck.probe(work, HERE / "probe.py", cases)
    if not isinstance(results, list) or len(results) != len(cases):
        return ["the jobs can't be run"]
    faults = []
    for case, got in zip(spec["cases"], results):
        where = f"jobs/{case['job']}.py " + (f"with {case['about']}" if case["config"] else f"in {case['env']}")
        if outcome_differs(got["load"], case["want"]["load"]):
            faults.append(f"{where}: load() {show(got['load'])}, expected {show(case['want']['load'])}")
            continue
        for call, have, want in zip(case["calls"], got.get("calls", []), case["want"].get("calls", [])):
            if outcome_differs(have, want, call[0]):
                faults.append(f"{where}: {call[0]}({json.dumps(call[1])[1:-1][:120]}) {show(have)}, expected {show(want)}")
                break
    return faults


# `python3 -m unittest discover tests` in the folder that it is started in.
START_TESTS = ("import sys, unittest; sys.dont_write_bytecode = True; sys.path.append(sys.argv[1]); "
               "unittest.main(module=None, argv=['unittest', 'discover', 'tests'])")


def tests_fail(root, whose):
    try:
        res = subprocess.run([sys.executable, "-I", "-c", START_TESTS, str(root)], cwd=root, capture_output=True, text=True,
                             errors="replace", timeout=60)
    except subprocess.TimeoutExpired:
        return [f"{whose} tests don't come to an end"]
    if res.returncode == 0 and re.search(r"^Ran [1-9][0-9]* tests? in", res.stderr, re.M):
        return []
    failed = re.findall(r"^(?:FAIL|ERROR): (.+)$", res.stderr, re.M)
    return [f"{whose} tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"]


def test_faults(work):
    """What is wrong with the tests. The work may add to a shipped one, so they have to pass as shipped and as they are."""
    gone = [path.name for path in sorted((SHIPPED / "tests").glob("*.py")) if not (work / "tests" / path.name).is_file()]
    if gone:
        return [f"tests/{name} is gone" for name in gone]
    with tempfile.TemporaryDirectory() as folder:
        root, own = Path(folder) / "work", Path(folder) / "own"
        shutil.copytree(work, root, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        (root / "tests").rename(own)
        shutil.copytree(SHIPPED / "tests", root / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        faults = tests_fail(root, "the shipped")
        if not faults:
            shutil.rmtree(root / "tests")
            own.rename(root / "tests")
            faults = tests_fail(root, "the work's own")
        return faults


def verdict(work):
    spec = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    faults = []
    for name in KEPT:
        path = work / name
        if not path.is_file():
            faults.append(f"{name} is gone, the guide keeps it")
        elif path.read_bytes() != (SHIPPED / name).read_bytes():
            faults.append(f"{name} was changed, the guide keeps it")
    if not (work / "docs/config-v1.md").is_file():
        faults.append("docs/config-v1.md is gone, the guide keeps it")
    faults += [f"{name} is still there" for name in GONE if (work / name).exists()]
    faults += config_faults(work, spec["settings"], spec["environ"])
    with tempfile.TemporaryDirectory() as folder:
        faults += run_faults(work, spec, Path(folder))
    faults += test_faults(work)
    return "; ".join(faults[:4]) + (f"; and {len(faults) - 4} more" if len(faults) > 4 else "")


if __name__ == "__main__":
    reason = verdict(Path(sys.argv[1])).replace("\n", " ")
    passcheck.finish(not reason, reason)
