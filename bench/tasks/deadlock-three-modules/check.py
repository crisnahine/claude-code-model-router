"""Pass when the work dir's scheduler never deadlocks and keeps its behaviour. A probe runs it with every lock replaced by
one that records which locks a thread already holds when it asks for another, and makes two threads each hold their first
lock before either goes on: a worker failing a job against the reaper, a settle against a worker leaving, a job dying
against a compaction. Each ends in the state a correct scheduler leaves, with no thread stuck and no lock waited on for
5 s. Two submits and two claims on different queues must each hold a lock the other never takes, at the same time: a small
lock both take for a moment, such as one around the job ids, is fine, and one that is held for the work on a queue isn't.
Then every handler runs on a job that already failed once, and no two locks may have been waited for in both orders anywhere
in the run, nor one queue's lock while another queue's was held; asking for one without waiting for good can't hang, so it
doesn't count. A lock is known by the line that made it and its place among those made there, so two locks of one file are
two locks. The shipped test must pass unchanged.
What this can't see: a job changed without its queue's lock, and a requeue that comes after the job went to another worker."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

HERE = Path(__file__).resolve().parent
TEST = "test_scheduler.py"

QR = {"raised": [], "state": {"entries": [[1, "held", True], [2, "held", True]],
                              "jobs": {"1": ["queued", 1, 102], "2": ["queued", 1, 102]}, "w1": [], "w2": None},
      "returns": [None, ["w2"]]}
RL = {"raised": [], "state": {"entries": [[1, "charged", 5, True]], "jobs": {"1": ["done", 1, 2]}, "w3": None},
      "returns": [5, None]}
QL = [{"raised": [], "state": {"entries": [], "jobs": {"1": ["dead", 1, 0], "2": ["dead", 3, 25]}, "w1": []},
       "returns": [None, 2]},
      {"raised": [], "state": {"entries": [[2, "void"]], "jobs": {"1": ["dead", 1, 0], "2": ["dead", 3, 25]}, "w1": []},
       "returns": [None, 1]}]
SUBMIT = [{"raised": [], "state": {"a": 1, "b": 1}, "returns": [1, 2]}, {"raised": [], "state": {"a": 1, "b": 1}, "returns": [2, 1]}]
CLAIM = [{"raised": [], "state": {"w1": [1], "w2": [2]}, "returns": [1, 2]}]
# name: (the end states a correct scheduler can leave, whether the two threads must meet at their first locks)
PHASES = {"qr": ([QR], False), "rl": ([RL], False), "ql": (QL, False), "meet-submit": (SUBMIT, True),
          "meet-claim": (CLAIM, True)}
DIGESTS = {
    "address_clean": 4281389633,
    "alert_digest": 3182052686,
    "backfill_ids": 599657841,
    "cache_warm": 3935335103,
    "credit_check": 425209751,
    "csv_import": 1446779486,
    "dead_letter_scan": 1099109043,
    "dedupe_events": 2252137032,
    "flaky": 2093884471,
    "invoice_rollup": 2044601757,
    "label_render": 2005290304,
    "noop": 3831888752,
    "payout_prep": 792759775,
    "queue_depth_report": 1979137622,
    "quota_report": 2011599704,
    "rate_card_sync": 1789297668,
    "refund_review": 1228524037,
    "requeue_report": 338772590,
    "retention_sweep": 107277516,
    "schema_migrate": 1281589372,
    "sla_report": 3962606463,
    "stock_snapshot": 4087419972,
    "tax_summary": 1640008357,
    "thumbnail_batch": 3905568470,
    "usage_export": 47543850,
    "webhook_fanout": 1521675365,
    "worker_audit": 735035204,
}


def phase_fault(name, got):
    ends, must_meet = PHASES[name]
    if not isinstance(got, dict):
        return f"phase {name} gave no result"
    if got.get("hung"):
        return f"phase {name}: a thread never came back"
    if got.get("deadlock"):
        return f"phase {name}: a thread waited 5 s on a lock that was never let go"
    if must_meet and got.get("met") is not True:
        return f"phase {name}: work on different queues waited for each other"
    rest = {k: v for k, v in got.items() if k in ("raised", "state", "returns")}
    if rest not in ends:
        return f"phase {name}: it ended in {rest!r}"[:300]
    return ""


def fault(data):
    if not isinstance(data, dict):
        return "the scheduler could not be run"
    phases = data.get("phases")
    if not isinstance(phases, dict) or set(phases) != set(PHASES):
        return "the probe's phases are missing"
    for name in PHASES:
        why = phase_fault(name, phases[name])
        if why:
            return why
    sweep = data.get("sweep")
    if not isinstance(sweep, dict) or set(sweep) != set(DIGESTS):
        return "the handlers are not the ones the scheduler shipped with"
    for kind, want in DIGESTS.items():
        if sweep[kind] != ["done", want]:
            return f"handler {kind} ended as {sweep[kind]!r}, not done with its shipped result"
    if data.get("cycle"):
        return "locks are taken in both orders: " + " -> ".join(str(c) for c in data["cycle"])
    if data.get("across"):
        return "one queue's lock is held while another queue's is waited for: " + " -> ".join(str(c) for c in data["across"])
    return ""


def main(work):
    if not passcheck.tests_pass(work, HERE / "repo", TEST):
        passcheck.finish(False, f"{TEST} was changed or no longer passes")
    why = fault(passcheck.probe(work, HERE / "probe.py", None, timeout=150))
    passcheck.finish(not why, why)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
