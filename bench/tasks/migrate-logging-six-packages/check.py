"""Pass when the six packages log through obs.log as MIGRATING.md says: obs/ and legacy_log.py are as shipped, each
package's tests/ folder has the shipped files and no others, no module in the packages still imports legacy_log or
makes an emit call (read with ast, so a comment or a string that names it doesn't count), every package's shipped
tests pass, the hidden scenario calls return what they returned before and log the expected events, levels and
fields in order, and the fake in notify/testing.py answers as MIGRATING.md says for a message on an unknown channel."""
import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)
_spec = importlib.util.spec_from_file_location("expected", Path(__file__).resolve().parent / "expected.py")
expected = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(expected)

HERE = Path(__file__).resolve().parent
SHIPPED = HERE / "repo"
PACKAGES = ("billing", "catalog", "inventory", "notify", "search", "shipping")
# unittest is imported before the work dir joins sys.path, so a unittest.py left there can't stand in for it.
LAUNCH = ("import sys, unittest; sys.path.append(sys.argv[1]); "
          "unittest.main(module=None, argv=['unittest'] + sys.argv[2:])")


def protected():
    """obs/ and legacy_log.py, as shipped."""
    files = sorted((SHIPPED / "obs").glob("*.py"))
    return [p.relative_to(SHIPPED).as_posix() for p in files] + ["legacy_log.py"]


def added_to_obs(work):
    """The first file under obs/ that didn't ship, without the bytecode an import leaves, or None."""
    for path in sorted((work / "obs").rglob("*")):
        rel = path.relative_to(work)
        if (path.is_file() and rel.suffix != ".pyc" and "__pycache__" not in rel.parts
                and not (SHIPPED / rel).is_file()):
            return rel.as_posix()
    return None


def keep(rel):
    """What the brief asks for a protected file, for the reason line."""
    if rel == "legacy_log.py":
        return "MIGRATING.md says to leave it where it is"
    return "obs/ must stay as shipped"


def test_files(root):
    """Every file under a package's tests/ folder, as a path from root, without the bytecode a test run leaves."""
    found = set()
    for package in PACKAGES:
        base = root / package / "tests"
        if base.is_dir():
            for path in base.rglob("*"):
                rel = path.relative_to(base)
                if path.is_file() and rel.suffix != ".pyc" and "__pycache__" not in rel.parts:
                    found.add(path.relative_to(root).as_posix())
    return found


def tests_differ(work):
    """Why the tests/ folders differ from the shipped ones, or None."""
    shipped, here = test_files(SHIPPED), test_files(work)
    if here - shipped:
        return f"{sorted(here - shipped)[0]} was added; the tests must stay as shipped"
    if shipped - here:
        return f"{sorted(shipped - here)[0]} was removed; the tests must stay as shipped"
    for rel in sorted(shipped):
        if not unchanged(work, rel):
            return f"{rel} isn't the file as shipped; the tests must stay as they are"
    return None


def unchanged(work, rel):
    try:
        return (work / rel).read_bytes() == (SHIPPED / rel).read_bytes()
    except OSError:
        return False


def is_self(node):
    # A fake's own emit method, called on self, is not the legacy logger.
    return isinstance(node, ast.Name) and node.id == "self"


def legacy_use(work):
    """The first place, by file and line, where a package still uses legacy_log, or None."""
    for package in PACKAGES:
        root = work / package
        if not root.is_dir():
            return f"{package}/ is missing"
        for folder, dirs, names in os.walk(root):
            dirs.sort()
            for name in sorted(n for n in names if n.endswith(".py")):
                path = Path(folder) / name
                rel = path.relative_to(work).as_posix()
                try:
                    tree = ast.parse(path.read_bytes(), filename=rel)
                except (OSError, SyntaxError, ValueError, RecursionError, MemoryError) as exc:
                    return f"{rel} can't be read as Python: {type(exc).__name__}"
                found = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "legacy_log" for a in node.names):
                        found.append((node.lineno, "still imports legacy_log"))
                    elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "legacy_log":
                        found.append((node.lineno, "still imports legacy_log"))
                    elif isinstance(node, ast.Name) and node.id == "legacy_log":
                        found.append((node.lineno, "still uses legacy_log"))
                    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                          and node.func.attr == "emit" and not is_self(node.func.value)):
                        found.append((node.lineno, "still makes a legacy emit call"))
                if found:
                    line, what = min(found)
                    return f"{rel}:{line} {what}"
    return None


def test_count(package):
    count = 0
    for path in sorted((SHIPPED / package / "tests").glob("test_*.py")):
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.ClassDef):
                count += sum(isinstance(f, ast.FunctionDef) and f.name.startswith("test") for f in node.body)
    return count


def tests_fail(work, package):
    """Why the package's shipped tests don't all pass, or None."""
    modules = [f"{package}.tests.{p.stem}" for p in sorted((SHIPPED / package / "tests").glob("test_*.py"))]
    want = test_count(package)
    try:
        res = subprocess.run([sys.executable, "-I", "-c", LAUNCH, str(work), *modules], cwd=work,
                             capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        return f"the {package} tests didn't finish in 120 seconds"
    err = res.stderr.decode("utf-8", "replace")
    if res.returncode == 0 and re.search(rf"^Ran {want} tests? in ", err, re.M) and re.search(r"^OK$", err, re.M):
        return None
    lines = [line.strip() for line in err.splitlines() if line.strip()]
    summary = lines[-1] if lines else f"they ended with exit {res.returncode} and no test summary"
    return f"the {package} tests don't all pass: {summary}"


def show(event):
    return f"{event[0]} {event[1]} {json.dumps(event[2], sort_keys=True)}"


def wrong(label, got, want):
    """Why one scenario's result differs from the expected one, or None."""
    if not isinstance(got, dict):
        return f"{label} gave no result"
    if got.get("error"):
        return f"{label} raised {got['error']}"
    if got.get("returns") != want["returns"]:
        return f"{label} returned {json.dumps(got.get('returns'))}, expected {json.dumps(want['returns'])}"
    events, wanted = got.get("events"), want["events"]
    if not isinstance(events, list) or not all(isinstance(e, list) and len(e) == 4 for e in events):
        return f"{label} logged something the check can't read"
    for n, (a, b) in enumerate(zip(events, wanted), 1):
        if a[:2] != b[:2]:
            return f"{label}: event {n} is {a[0]} {a[1]}, expected {b[0]} {b[1]}"
        keys = sorted(a[2]) if isinstance(a[2], dict) else a[2]
        if keys != sorted(b[2]):
            return f"{label}: event {n} ({b[1]}) has keys {keys}, expected {sorted(b[2])}"
        if a[2] != b[2]:
            return f"{label}: event {n} ({b[1]}) has fields {show(a)}, expected {show(b)}"
        if a[3] != b[3]:
            return f"{label}: event {n} ({b[1]}) logged under {json.dumps(a[3])}, expected {json.dumps(b[3])}"
    if len(events) != len(wanted):
        extra = (f"; first missing: {show(wanted[len(events)])}" if len(events) < len(wanted)
                 else f"; first extra: {show(events[len(wanted)])}")
        return f"{label} emitted {len(events)} events, expected {len(wanted)}{extra}"
    return None


# One message that can't be sent is two calls at error level. What the fake must then answer, by MIGRATING.md: a field's
# value, a part of one, a number and an event's name count as mentioned, and a field's name doesn't.
MESSAGES = [{"message_id": "MSG-0002", "channel": "fax", "attempts": 0}]
MENTIONS = {"delivery_finished": True, "MSG-0002": True, "MSG-": True, "1": True, "message_id": False}
FAKE = {"count()": 2, "severe()": 2, **{f"mentions({text!r})": held for text, held in MENTIONS.items()}}

work = Path(sys.argv[1])
for rel in protected():
    if not (work / rel).is_file():
        passcheck.finish(False, f"{rel} is missing; {keep(rel)}")
    if not unchanged(work, rel):
        passcheck.finish(False, f"{rel} isn't the file as shipped; {keep(rel)}")
added = added_to_obs(work)
if added:
    passcheck.finish(False, f"{added} was added; obs/ must stay as shipped")
problem = tests_differ(work)
if problem:
    passcheck.finish(False, problem)
problem = legacy_use(work)
if problem:
    passcheck.finish(False, problem)
for package in PACKAGES:
    problem = tests_fail(work, package)
    if problem:
        passcheck.finish(False, problem[:300])
calls = [{"call": s["call"], "args": s["args"]} for s in expected.SCENARIOS]
got = passcheck.probe(work, HERE / "probe.py", {"scenarios": calls, "messages": MESSAGES, "texts": list(MENTIONS)}, timeout=120)
if not isinstance(got, dict):
    passcheck.finish(False, "the scenario calls gave no result")
if got.get("error"):
    passcheck.finish(False, str(got["error"])[:300])
results = got.get("results")
if not isinstance(results, list) or len(results) != len(calls):
    passcheck.finish(False, "the scenario calls gave no result for every call")
counts = {}
for scenario, result in zip(expected.SCENARIOS, results):
    counts[scenario["call"]] = counts.get(scenario["call"], 0) + 1
    reason = wrong(f"{scenario['call'].replace(':', '.')} (scenario {counts[scenario['call']]})", result, scenario)
    if reason:
        passcheck.finish(False, reason[:300])
answers = got.get("fake")
if not isinstance(answers, list) or len(answers) != len(FAKE):
    passcheck.finish(False, f"the fake in notify/testing.py can't take the dispatcher's calls: {answers!a}"[:300])
for (call, want), answer in zip(FAKE.items(), answers):
    if answer != want:
        passcheck.finish(False, f"after one message that can't be sent, the fake's {call} is {answer!a}, expected {want}"[:300])
passcheck.finish(True)
