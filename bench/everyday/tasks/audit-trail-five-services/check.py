"""Pass when the five services write the audit trail as docs/audit-standard.md and docs/audit-actions.md say:

- each call of the scenarios in cases.json leaves exactly the events that it should, in their order,
- what the calls give, raise and store is as it was,
- when the trail is down, the caller gets TrailDown and nothing has changed, but for what the standard leaves in place,
- an event is the last step before the commit, so nothing changes after it,
- the bank is asked after `started` was written and committed,
- kit/trail.py and the tables are as they were,
- the shipped tests are there and pass, and so do those that the work adds.

make_cases.py writes cases.json.
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = HERE / "repo"
KEPT = ["kit/trail.py"] + [f"services/{name}/schema.sql" for name in ("identity", "tenants", "payments", "repairs", "documents")]


def short(value, most=150):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text if len(text) <= most else text[:most] + "..."


def events_differ(got, want):
    for n, (have, wanted) in enumerate(zip(got, want), 1):
        if have != wanted:
            for key in sorted(set(have) | set(wanted)):
                if key not in have:
                    return f"event {n} ({wanted['action']}) has no {key}"
                if key not in wanted:
                    return f"event {n} ({wanted['action']}) has a key too many, {key}"
                if have[key] != wanted[key]:
                    return f"event {n} ({wanted['action']}): {key} is {short(have[key])}, expected {short(wanted[key])}"
    if len(got) < len(want):
        return f"no event {want[len(got)]['action']} {want[len(got)]['outcome']}"
    if len(got) > len(want):
        extra = got[len(want)]
        return f"an event too many, {short(extra.get('action'))} {short(extra.get('outcome'))}"
    return ""


def outcome_differs(got, want):
    if "raises" in want:
        if "raises" not in got:
            return f"gives {short(got['gives'])}, expected {want['raises'][0]}"
        if got["raises"][0] != want["raises"][0] or got["text"] != want["text"]:
            return f"raises {got['raises'][0]}: {got['text'][:120]}, expected {want['raises'][0]}: {want['text'][:120]}"
        return ""
    if "raises" in got:
        return f"raises {got['raises'][0]}: {got['text'][:120]}, expected {short(want['gives'])}"
    return "" if got["gives"] == want["gives"] else f"gives {short(got['gives'])}, expected {short(want['gives'])}"


def step_differs(got, want):
    if want["events"] and not got["events"]:
        return events_differ([], want["events"])
    for down_at, down in zip(want["try down at"], got["downs"]):
        when = f"with the trail down for event {down_at}"
        if "raises" not in down or "TrailDown" not in down["raises"]:
            what = f"raises {down['raises'][0]}" if "raises" in down else "gives a result"
            return f"{when} {what}, expected TrailDown"
        if down["changed"] or down["left open"]:
            return f"{when} has changed the data"
        if down["orders"]:
            return f"{when} has asked the bank"
        if down["events"] != want["events"][:down_at - 1]:
            return f"{when} wrote other events before that"
    wrong = events_differ(got["events"], want["events"]) or outcome_differs(got, want)
    if wrong:
        return wrong
    if got["left open"]:
        return "leaves its transaction open"
    if got["changed after"] and not want["changed after"]:
        return "changes the data after its event"
    if got["orders"] != want["orders"]:
        return f"asks the bank {short(got['orders'], 220)}, expected {short(want['orders'], 220)}"
    return ""


def state_differs(got, want):
    for table, rows in want.items():
        if got.get(table) != rows:
            missing = [row for row in rows if row not in got.get(table, [])]
            extra = [row for row in got.get(table, []) if row not in rows]
            return f"{table} ends with {short((extra or ['fewer rows'])[0])}, expected {short((missing or ['no such row'])[0])}"
    return ""


# `python3 -m unittest discover -s tests -t .` in the folder that it is started in.
START_TESTS = ("import sys, unittest; sys.dont_write_bytecode = True; sys.path.append(sys.argv[1]); "
               "unittest.main(module=None, argv=['unittest', 'discover', '-s', 'tests', '-t', '.'])")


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
        if not path.is_file() or path.read_bytes() != (SHIPPED / name).read_bytes():
            faults.append(f"{name} isn't as it was")
    results = passcheck.probe(work, HERE / "probe.py", spec["scenarios"])
    if not isinstance(results, list) or len(results) != len(spec["scenarios"]):
        return "; ".join(faults + ["the services can't be run"])
    for scenario, got, want in zip(spec["scenarios"], results, spec["want"]):
        for n, (step, have, wanted) in enumerate(zip(scenario["steps"], got["steps"], want["steps"]), 1):
            wrong = step_differs(have, {**wanted, "try down at": step.get("try down at", [])})
            if wrong:
                faults.append(f"{scenario['service']}.{step['do']} ({scenario['about']}, call {n}): {wrong}")
                if len([fault for fault in faults if fault.startswith(scenario["service"] + ".")]) >= 4:
                    break
        else:
            wrong = state_differs(got["state"], want["state"])
            if wrong:
                faults.append(f"{scenario['service']} ({scenario['about']}): {wrong}")
    faults += test_faults(work)
    return "; ".join(faults[:4]) + ("; and more" if len(faults) > 4 else "")


if __name__ == "__main__":
    reason = verdict(Path(sys.argv[1])).replace("\n", " ")
    passcheck.finish(not reason, reason)
