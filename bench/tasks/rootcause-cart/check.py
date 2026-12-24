"""Pass when test_cart.py, unchanged, passes, two new carts never share items, and an item goes into the
cart that is passed in, an empty one too."""
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1])
SHIPPED = Path(__file__).resolve().parent / "repo"
# test_cart.py passes, items in a second new cart, a cart passed in is the one returned, its items, items in an empty one passed in
WANT = [True, 1, True, 2, 1]

result = passcheck.probe(WORK, Path(__file__).resolve().parent / "probe.py", None)
if not (isinstance(result, dict) and "got" in result):
    passcheck.finish(False, f"the work dir's code gave no result: {result!r}"[:300])
shape = result["got"]
got = [passcheck.tests_pass(WORK, SHIPPED, "test_cart.py"), *shape]
passcheck.finish(got == WANT, passcheck.differs(got, WANT))
