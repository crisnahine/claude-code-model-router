"""Pass when prices, invalidation, deletion, bulk refresh, the sweep and the cache report are per tenant, for
any ids."""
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
got = result["got"]
WANT = [100, 200, 200, ["p1"], [], 150, ["p1"], 1, 2, ["y:p"], ["p"], ["p1", "p2"], 250, 150, [], ["p"], ["p1"],
        ["p1", "p2"], ["p2"], ["p1"], 150, 150, "deleted"]
passcheck.finish(got == WANT, passcheck.differs(got, WANT))
