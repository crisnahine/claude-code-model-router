"""Pass when LICENCES.json gives each of the 50 vendored packages the version its METADATA states and the SPDX identifier of
the licence it ships, and lists exactly the packages our policy does not allow. The score is the packages with both right
out of 50; a stray is a listed package that doesn't exist or a package wrongly listed as not allowed."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


facts = load("facts", HERE / "facts.py")
PACKAGES, NOT_ALLOWED = facts.PACKAGES, set(facts.NOT_ALLOWED)
KEYS = ("package", "version", "spdx")


def ids(text):
    return sorted(part.strip().casefold() for part in text.split(" OR "))


def verdict(data):
    """(reason, packages right, strays)."""
    if set(data) != {"packages", "not_allowed"} or not isinstance(data["packages"], list) \
            or not isinstance(data["not_allowed"], list):
        return "LICENCES.json is missing or isn't exactly {packages, not_allowed}", 0, 0
    got = {}
    for n, item in enumerate(data["packages"], 1):
        if not isinstance(item, dict) or set(item) != set(KEYS) or not all(isinstance(item[k], str) for k in KEYS):
            return f"item {n} isn't an object with exactly package, version and spdx as strings", 0, 0
        name = item["package"].strip().replace("\\", "/").strip("/")
        name = name[len("vendor/"):] if name.startswith("vendor/") else name
        if name in got:
            return f"{name[:80]} is listed more than once", 0, 0
        got[name] = item
    problems = [f"missing {p}" for p in sorted(set(PACKAGES) - set(got))]
    extra = sorted(set(got) - set(PACKAGES))
    strays = len(extra)
    problems += [f"{p[:80]} should not be listed" for p in extra]
    right = 0
    for p in sorted(set(got) & set(PACKAGES)):
        version, spdx = PACKAGES[p]
        ok = True
        if got[p]["version"].strip() != version:
            problems.append(f"{p} version is {got[p]['version'].strip()}, expected {version}")
            ok = False
        if ids(got[p]["spdx"]) != ids(spdx):
            problems.append(f"{p} spdx is {got[p]['spdx'].strip()}, expected {spdx}")
            ok = False
        right += ok
    if not all(isinstance(p, str) for p in data["not_allowed"]):
        return "not_allowed must be a list of package names", right, strays
    listed = [p.strip().replace("\\", "/").strip("/") for p in data["not_allowed"]]
    listed = [p[len("vendor/"):] if p.startswith("vendor/") else p for p in listed]
    for p in sorted({p for p in listed if listed.count(p) > 1}):
        problems.append(f"{p[:80]} is listed more than once in not_allowed")
    problems += [f"missing {p}" for p in sorted(NOT_ALLOWED - set(listed))]
    wrong = sorted(set(listed) - NOT_ALLOWED)
    strays += len(wrong)
    problems += [f"{p[:80]} should not be listed" for p in wrong]
    reason = "; ".join(problems[:4]) + (f" and {len(problems) - 4} more" if len(problems) > 4 else "")
    return reason, right, strays


reason, right, strays = verdict(passcheck.answer(Path(sys.argv[1]), "LICENCES.json"))
passcheck.finish(not reason, reason, score={"found": right, "of": len(PACKAGES), "stray": strays})
