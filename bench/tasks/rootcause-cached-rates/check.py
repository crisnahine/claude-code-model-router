"""Pass when test_pricing.py, unchanged, passes, a region is still read from the source once however often it
is priced, and pricing never changes the cached rows."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1])
SHIPPED = Path(__file__).resolve().parent / "repo"

FULL = {"pen": 100, "book": 1500, "lamp": 4999}
result = passcheck.probe(WORK, Path(__file__).resolve().parent / "probe.py", None)
if not (isinstance(result, dict) and "got" in result):
    passcheck.finish(False, f"the work dir's code gave no result: {result!r}"[:300])
sales, cached, loads, us_lamp = result["got"]
sales = [tuple(pair) for pair in sales]
tests = passcheck.tests_pass(WORK, SHIPPED, "test_pricing.py")
want_sales = [({k: v * (100 - percent) // 100 for k, v in FULL.items()}, FULL) for percent in (10, 25, 50, 10)]
if not tests:
    passcheck.finish(False, "test_pricing.py no longer passes")
if sales != want_sales:
    passcheck.finish(False, passcheck.differs(sales, want_sales))
if cached != [{"sku": k, "price": v} for k, v in FULL.items()]:
    passcheck.finish(False, "pricing changed the cached rows")
if loads != 1:
    passcheck.finish(False, f"a region was read {loads} times, expected once")
passcheck.finish(us_lamp == 5499, f"the us lamp is {us_lamp}, expected 5499")
