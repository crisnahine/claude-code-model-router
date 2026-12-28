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
    ranking = importlib.import_module("ranking")
    players = [{"name": n, "score": s} for n, s in (("a", 3), ("b", 100), ("c", 20), ("d", 1000), ("e", 9.2), ("g", 9.5), ("f", 9.8))]
    tied = [{"name": n, "score": 7} for n in ("bo", "al", "cy")]
    out = {"got": [p["name"] for p in ranking.top(players, 7)],
           "tied": [[p["name"] for p in ranking.top(given, 3)] for given in (tied, tied[::-1])]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
