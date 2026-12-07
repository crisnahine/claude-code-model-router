"""Pass when test_ranking.py, unchanged, passes, and scores order as numbers."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1])
SHIPPED = Path(__file__).resolve().parent / "repo"

result = passcheck.probe(WORK, Path(__file__).resolve().parent / "probe.py", None)
if not (isinstance(result, dict) and "got" in result):
    passcheck.finish(False, f"the work dir's code gave no result: {result!r}"[:300])
order = result["got"]
tests = passcheck.tests_pass(WORK, SHIPPED, "test_ranking.py")
passcheck.finish(tests and order == ["d", "b", "c", "a"],
                 "test_ranking.py no longer passes" if not tests else passcheck.differs(order, ["d", "b", "c", "a"]))
