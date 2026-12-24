"""Pass when EFFECTIVE.json gives, for each of the 27 service and cluster pairs, the four settings the config resolves to and
at most 2 of the 108 values are wrong. An answer that left out a rule in SKIPPED fails too, though one value turns on that
rule. The reason and the score give how many were right."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WANT = {'payments-api@us-east-1': {'request_timeout_ms': 800, 'connect_timeout_ms': 160, 'max_retries': 4, 'pool_size': 48}, 'payments-api@eu-central-1': {'request_timeout_ms': 800, 'connect_timeout_ms': 160, 'max_retries': 4, 'pool_size': 24}, 'payments-api@sa-east-1': {'request_timeout_ms': 6000, 'connect_timeout_ms': 1200, 'max_retries': 6, 'pool_size': 24}, 'payments-worker@us-east-2': {'request_timeout_ms': 10000, 'connect_timeout_ms': 2000, 'max_retries': 1, 'pool_size': 36}, 'payments-worker@eu-central-1': {'request_timeout_ms': 800, 'connect_timeout_ms': 160, 'max_retries': 5, 'pool_size': 36}, 'payments-worker@eu-central-2': {'request_timeout_ms': 10000, 'connect_timeout_ms': 2000, 'max_retries': 5, 'pool_size': 40}, 'payments-worker@us-east-1': {'request_timeout_ms': 800, 'connect_timeout_ms': 160, 'max_retries': 1, 'pool_size': 48}, 'payments-worker@ap-south-2': {'request_timeout_ms': 10000, 'connect_timeout_ms': 2000, 'max_retries': 1, 'pool_size': 36}, 'search-api@us-east-1': {'request_timeout_ms': 700, 'connect_timeout_ms': 140, 'max_retries': 3, 'pool_size': 30}, 'search-api@ap-south-1': {'request_timeout_ms': 700, 'connect_timeout_ms': 140, 'max_retries': 2, 'pool_size': 48}, 'search-indexer@eu-central-2': {'request_timeout_ms': 3000, 'connect_timeout_ms': 600, 'max_retries': 4, 'pool_size': 40}, 'search-indexer@ap-south-2': {'request_timeout_ms': 4500, 'connect_timeout_ms': 900, 'max_retries': 2, 'pool_size': 36}, 'billing-worker@ap-south-2': {'request_timeout_ms': 10000, 'connect_timeout_ms': 2000, 'max_retries': 1, 'pool_size': 12}, 'billing-worker@us-east-1': {'request_timeout_ms': 10000, 'connect_timeout_ms': 2000, 'max_retries': 1, 'pool_size': 48}, 'billing-api@sa-east-2': {'request_timeout_ms': 9000, 'connect_timeout_ms': 1800, 'max_retries': 6, 'pool_size': 24}, 'billing-api@ap-south-1': {'request_timeout_ms': 1700, 'connect_timeout_ms': 340, 'max_retries': 2, 'pool_size': 48}, 'billing-api@sa-east-1': {'request_timeout_ms': 6000, 'connect_timeout_ms': 1200, 'max_retries': 6, 'pool_size': 24}, 'auth-api@us-east-2': {'request_timeout_ms': 1700, 'connect_timeout_ms': 250, 'max_retries': 3, 'pool_size': 24}, 'auth-api@sa-east-2': {'request_timeout_ms': 9000, 'connect_timeout_ms': 250, 'max_retries': 6, 'pool_size': 24}, 'auth-worker@eu-central-1': {'request_timeout_ms': 3500, 'connect_timeout_ms': 700, 'max_retries': 4, 'pool_size': 36}, 'auth-worker@sa-east-1': {'request_timeout_ms': 6000, 'connect_timeout_ms': 1200, 'max_retries': 5, 'pool_size': 24}, 'media-transcoder@us-east-1': {'request_timeout_ms': 5000, 'connect_timeout_ms': 1000, 'max_retries': 4, 'pool_size': 12}, 'media-transcoder@ap-south-1': {'request_timeout_ms': 4500, 'connect_timeout_ms': 900, 'max_retries': 2, 'pool_size': 48}, 'notify-worker@sa-east-1': {'request_timeout_ms': 6000, 'connect_timeout_ms': 1200, 'max_retries': 0, 'pool_size': 24}, 'catalog-api@eu-central-2': {'request_timeout_ms': 2200, 'connect_timeout_ms': 440, 'max_retries': 4, 'pool_size': 40}, 'catalog-api@us-east-2': {'request_timeout_ms': 1700, 'connect_timeout_ms': 340, 'max_retries': 2, 'pool_size': 6}, 'reports-job@ap-south-2': {'request_timeout_ms': 20000, 'connect_timeout_ms': 4000, 'max_retries': 0, 'pool_size': 18}}
KEYS = ['request_timeout_ms', 'connect_timeout_ms', 'max_retries', 'pool_size']
ALLOWED_WRONG = 2
# What an answer that leaves out one rule gives for all the values that turn on it.
SKIPPED = {'a pin at step 7': {('catalog-api@eu-central-2', 'pool_size'): 6}}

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
