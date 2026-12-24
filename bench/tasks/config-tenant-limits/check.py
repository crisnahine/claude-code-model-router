"""Pass when RESOLVED.json gives, for each of the 14 tenants, the five limits the config resolves to and at most 2 of
the 70 values are wrong. Where the pages leave two readings open (ALSO_RIGHT) both are right. An answer that left out one
of the rules in SKIPPED fails too, though one value turns on that rule. The reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = {'t-ardent': {'rate_limit_rps': 75, 'upload_max_mb': 100, 'session_timeout_s': 7200, 'retention_days': 45, 'webhook_retries': 5}, 't-bellamy': {'rate_limit_rps': 1200, 'upload_max_mb': 250, 'session_timeout_s': 7200, 'retention_days': 180, 'webhook_retries': 6}, 't-corvid': {'rate_limit_rps': 20, 'upload_max_mb': 20, 'session_timeout_s': 120, 'retention_days': 30, 'webhook_retries': 1}, 't-dunmore': {'rate_limit_rps': 20, 'upload_max_mb': 20, 'session_timeout_s': 7200, 'retention_days': 7, 'webhook_retries': 1}, 't-eastlake': {'rate_limit_rps': 100, 'upload_max_mb': 100, 'session_timeout_s': 7200, 'retention_days': 90, 'webhook_retries': 5}, 't-fenwick': {'rate_limit_rps': 25, 'upload_max_mb': 50, 'session_timeout_s': 7200, 'retention_days': 90, 'webhook_retries': 3}, 't-gantry': {'rate_limit_rps': 1200, 'upload_max_mb': 250, 'session_timeout_s': 900, 'retention_days': 120, 'webhook_retries': 5}, 't-hollis': {'rate_limit_rps': 1000, 'upload_max_mb': 1024, 'session_timeout_s': 7200, 'retention_days': 14, 'webhook_retries': 8}, 't-ironside': {'rate_limit_rps': 10, 'upload_max_mb': 50, 'session_timeout_s': 7200, 'retention_days': 7, 'webhook_retries': 0}, 't-jasper': {'rate_limit_rps': 100, 'upload_max_mb': 500, 'session_timeout_s': 7200, 'retention_days': 30, 'webhook_retries': 5}, 't-kestrel': {'rate_limit_rps': 1200, 'upload_max_mb': 1024, 'session_timeout_s': 5400, 'retention_days': 730, 'webhook_retries': 10}, 't-lorimer': {'rate_limit_rps': 100, 'upload_max_mb': 100, 'session_timeout_s': 900, 'retention_days': 30, 'webhook_retries': 5}, 't-marlow': {'rate_limit_rps': 1200, 'upload_max_mb': 1024, 'session_timeout_s': 7200, 'retention_days': 90, 'webhook_retries': 6}, 't-nethers': {'rate_limit_rps': 1200, 'upload_max_mb': 500, 'session_timeout_s': 7200, 'retention_days': 180, 'webhook_retries': 6}}
# docs/ENV.md doesn't say which variable wins when both set a key. By its page's own rule, that the more specific of two
# rules is applied before the more general one, the global variable has the last word.
ALSO_RIGHT = {'t-kestrel': {'session_timeout_s': 7200}}
KEYS = ['rate_limit_rps', 'upload_max_mb', 'session_timeout_s', 'retention_days', 'webhook_retries']
ALLOWED_WRONG = 2
# What an answer that leaves out one rule gives for all the values that turn on it.
SKIPPED = {'step 2, the file of the environment,': {('t-ardent', 'retention_days'): 30}, 'a lock at step 5': {('t-eastlake', 'retention_days'): 400}, 'a lock at step 6': {('t-gantry', 'webhook_retries'): 6}, 'a plan_max above the max': {('t-kestrel', 'retention_days'): 400}, "a tenant's variable for a locked key": {('t-hollis', 'retention_days'): 90}}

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
