"""Run the work's code in a child, so code that exits at import can't pass for the check."""
import importlib.util
import json
import os
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1])
import itertools

payload = json.load(sys.stdin)
try:
    module = passcheck.load(WORK, "semver")
    compare, best = module.compare, module.max_satisfying
    ORDER, V = payload["order"], payload["versions"]
    order = [compare(ORDER[i], ORDER[j]) for i, j in itertools.product(range(len(ORDER)), repeat=2)]
    equal = [(compare(a, b), compare(b, a)) for a, b in payload["equal"]]
    invalid = [(passcheck.raises(compare, bad, "1.0.0"), passcheck.raises(compare, "1.0.0", bad)) for bad in payload["invalid"]]
    ranges = [best(V, r) for r in payload["ranges"]]
    build = [best(["1.3.0+b", "1.3.0+a"], "^1.0.0"), best([], "^1.0.0")]
    bad_ranges = [passcheck.raises(best, V, r) for r in payload["bad_ranges"]]
    out = {"got": [order, equal, invalid, ranges, build, bad_ranges]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
