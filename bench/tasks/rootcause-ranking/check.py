"""Pass when test_ranking.py, unchanged, passes, scores order as numbers, and players with one score still go by name, up or
down, in whatever order they come."""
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
want = ["d", "b", "c", "f", "g", "e", "a"]
if not tests or order != want:
    passcheck.finish(False, "test_ranking.py no longer passes" if not tests else passcheck.differs(order, want))
one, other = result["tied"]
passcheck.finish(one == other and one in (["al", "bo", "cy"], ["cy", "bo", "al"]),
                 f"three players with one score rank as {one}, and as {other} when they come the other way round, not by name")
