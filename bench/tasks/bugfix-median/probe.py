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
try:
    passcheck.use_work(WORK)
    median = passcheck.load(WORK, "stats").median
    values = [4, 1, 3, 2]
    out = {"got": [median([3, 1, 2]), median(values), values, median([1, 2]), median([5]), median([1, 1, 2, 2]),
                   median([7, 3, 5, 1, 9]), passcheck.raises(median, [])]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
