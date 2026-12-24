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
    cart = importlib.import_module("cart")
    a, b = cart.add_item("a", 1), cart.add_item("b", 1)
    kept = cart.add_item("c", 1, items=a)
    mine = []
    cart.add_item("d", 1, items=mine)
    out = {"got": [len(b), kept is a, len(a), len(mine)]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
