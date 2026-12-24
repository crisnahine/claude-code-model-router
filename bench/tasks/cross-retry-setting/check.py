"""Pass when fetch and upload both make `retries` attempts, read on every call, from a file that changed too, 3 by default,
and stop and return as they did: fetch at a response, an empty one too, with that response, else None; upload at a success
with True, else False."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1])
result = passcheck.probe(WORK, Path(__file__).resolve().parent / "probe.py", None)
if not (isinstance(result, dict) and "got" in result):
    passcheck.finish(False, f"the work dir's code gave no result: {result!r}"[:300])
seen = [tuple(pair) for pair in result["got"]]
WANT = [(3, 3), (5, 5), (1, 1), (4, 4)]
if seen != WANT:
    passcheck.finish(False, f"(fetch, upload) attempts by setting (none, 5, 1, 4 in the file that held 1) are {seen}, expected {WANT}")
# With 3 attempts: what each returns, and after how many calls.
KEPT = {"fetch, answered at the second try": ("", 2), "fetch, never answered": (None, 3),
        "upload, taken at the second try": (True, 2), "upload, never taken": (False, 3)}
for case, want in KEPT.items():
    got = tuple(result["kept"][case])
    if got != want:
        passcheck.finish(False, f"{case}, gave {got} as (result, calls), expected {want}")
passcheck.finish(True)
