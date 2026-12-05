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
payload = json.load(sys.stdin)
try:
    allocate = passcheck.load(WORK, "money").allocate
    got = [allocate(t, list(w)) for t, w in payload["cases"]]
    ints = [all(type(x) is int for x in allocate(t, list(w))) for t, w in payload["cases"]]
    rejected = [passcheck.raises(allocate, 10, bad) for bad in payload["bad"]]
    out = {"got": [got, ints, rejected]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
