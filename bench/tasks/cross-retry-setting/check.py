"""Pass when fetch and upload both make `retries` attempts, read on every call, 3 by default."""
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
passcheck.finish(seen == [(3, 3), (5, 5), (1, 1)],
                 f"(fetch, upload) attempts by setting (none, 5, 1) are {seen}, expected [(3, 3), (5, 5), (1, 1)]")
