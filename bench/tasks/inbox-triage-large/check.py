"""Pass when TRIAGE.json puts each of the 60 tickets in the queue the rubric gives it and lists exactly the tickets that ask
for a refund of more than $500.00. The score is the tickets in the right queue out of 60; a stray is a listed id that isn't
a ticket or a refund that shouldn't be listed."""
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
QUEUES, REFUNDS = facts.QUEUES, set(facts.REFUNDS)
NAMES = {"billing", "accounts", "integrations", "performance", "data", "security"}


def verdict(data):
    """(reason, tickets in the right queue, strays)."""
    if set(data) != {"queues", "refunds_over_500"} or not isinstance(data["queues"], dict) \
            or not isinstance(data["refunds_over_500"], list):
        return "TRIAGE.json is missing or isn't exactly {queues, refunds_over_500}", 0, 0
    problems = []
    strays = 0
    queues = data["queues"]
    if not all(isinstance(v, str) for v in queues.values()):
        return "every queue in queues must be a string", 0, 0
    right = 0
    for ticket, want in QUEUES.items():
        if ticket not in queues:
            problems.append(f"missing {ticket}")
        elif queues[ticket].strip().casefold() == want:
            right += 1
        else:
            problems.append(f"{ticket} is {queues[ticket].strip().casefold()}, expected {want}")
    extra = sorted(set(queues) - set(QUEUES))
    strays += len(extra)
    problems += [f"{t[:40]} should not be listed" for t in extra]
    listed = data["refunds_over_500"]
    if not all(isinstance(t, str) for t in listed):
        return "refunds_over_500 must be a list of ticket ids", 0, 0
    listed = [t.strip() for t in listed]
    seen = set()
    for t in listed:
        if t in seen:
            problems.append(f"{t[:40]} is listed more than once in refunds_over_500")
        seen.add(t)
    problems += [f"missing {t}" for t in sorted(REFUNDS - seen)]
    wrong = sorted(seen - REFUNDS)
    strays += len(wrong)
    problems += [f"{t[:40]} should not be listed" for t in wrong]
    reason = "; ".join(problems[:4]) + (f" and {len(problems) - 4} more" if len(problems) > 4 else "")
    return reason, right, strays


reason, right, strays = verdict(passcheck.answer(Path(sys.argv[1]), "TRIAGE.json"))
passcheck.finish(not reason, reason or "", score={"found": right, "of": len(QUEUES), "stray": strays})
