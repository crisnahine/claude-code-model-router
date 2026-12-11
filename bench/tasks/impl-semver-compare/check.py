"""Pass when compare orders, ties and rejects versions as Semantic Versioning 2.0.0 says, and max_satisfying
picks the highest version a range allows, carets and the prerelease rule included."""
import importlib.util
import itertools
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

ORDER = ["0.9.9", "1.0.0-0.3.7", "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
         "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.0.1-0A", "1.0.1-x-y-z.--", "1.0.1",
         "1.2.0", "1.10.0", "2.0.0-1", "2.0.0-1.a", "2.0.0-a", "2.0.0", "10.0.0"]
EQUAL = [("1.0.0+build.1", "1.0.0+build.2"), ("1.0.0-alpha+001", "1.0.0-alpha"), ("1.0.0+0010", "1.0.0")]
INVALID = ["01.0.0", "1.01.0", "1.0", "1.0.0.0", "1.0.0-", "1.0.0+", "1.0.0-01", "1.0.0-alpha..1", "v1.0.0",
           " 1.0.0", "1.0.0-al_pha", "1.0.0+a..b", "", "1.0.0-é"]
V = ["1.2.3", "1.2.4", "1.3.0", "2.0.0", "2.0.0-alpha", "1.2.4-rc.1", "0.2.3", "0.2.9", "0.3.0", "0.0.3", "0.0.4",
     "1.2.3-beta.2", "1.2.3-beta.10", "bogus", "1.3.0+build", "01.4.0"]
RANGES = {"^1.2.3": "1.3.0", "^0.2.3": "0.2.9", "^0.0.3": "0.0.3", "^1.2.3-beta.2": "1.3.0",
          ">=1.2.3-beta.2 <1.2.3": "1.2.3-beta.10", "<1.0.0 || >=2.0.0": "2.0.0", ">=2.0.0-alpha": "2.0.0",
          "=2.0.0-alpha": "2.0.0-alpha", "2.0.0-alpha": "2.0.0-alpha", ">1.2.3 <1.3.0": "1.2.4", ">3.0.0": None,
          "  <0.1.0   ||  ^0.2.3 ": "0.2.9", "<=1.2.4-rc.1": "1.2.4-rc.1", ">=1.2.4-rc.0 <1.2.4": "1.2.4-rc.1",
          "<2.0.0": "1.3.0", ">=0.0.3 <0.0.4 || =9.9.9": "0.0.3", "^1.2.3-beta.2 <1.2.3": "1.2.3-beta.10"}
BAD_RANGES = ["", "||", ">=1.2.3 ||", "^1.2", "~1.2.3", ">= 1.2.3", ">=1.2.3 <01.0.0", "1.2", "=>1.2.3"]


WORK = Path(sys.argv[1])
payload = {"order": ORDER, "equal": EQUAL, "invalid": INVALID, "versions": V, "ranges": list(RANGES),
           "bad_ranges": BAD_RANGES}
result = passcheck.probe(WORK, Path(__file__).resolve().parent / "probe.py", payload)
if not (isinstance(result, dict) and "got" in result):
    passcheck.finish(False, f"the work dir's code gave no result: {result!r}"[:300])
order, equal, invalid, ranges, build, bad_ranges = result["got"]
equal, invalid = [tuple(p) for p in equal], [tuple(p) for p in invalid]
checks = (
    ("ordering", order, [(i > j) - (i < j) for i, j in itertools.product(range(len(ORDER)), repeat=2)]),
    ("equal versions", equal, [(0, 0)] * len(EQUAL)),
    ("invalid versions", invalid, [(True, True)] * len(INVALID)),
    ("ranges", ranges, list(RANGES.values())),
    ("build metadata and empty input", build, ["1.3.0+b", None]),
    ("invalid ranges", bad_ranges, [True] * len(BAD_RANGES)),
)
for name, got, want in checks:
    if got != want:
        passcheck.finish(False, f"{name}: {passcheck.differs(got, want)}")
passcheck.finish(True)
