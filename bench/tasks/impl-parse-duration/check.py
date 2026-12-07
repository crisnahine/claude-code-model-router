import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)


GOOD = {"1h30m": 5400, "45s": 45, "2d": 172800, "1d2h3m4s": 93784, "0m": 0, "10m5s": 605, "100h": 360000}
BAD = ["", "1x", "30m1h", "1h1h", "1.5h", "-1h", "1 h", "h", "90", "1h 30m"]
WORK = Path(sys.argv[1])
result = passcheck.probe(WORK, Path(__file__).resolve().parent / "probe.py", {"good": list(GOOD), "bad": BAD})
if not (isinstance(result, dict) and "got" in result):
    passcheck.finish(False, f"the work dir's code gave no result: {result!r}"[:300])
got = result["got"]
want = list(GOOD.values()) + [True] * len(BAD)
passcheck.finish(got == want, passcheck.differs(got, want))
