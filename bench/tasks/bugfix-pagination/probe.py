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
    page_slice = passcheck.load(WORK, "pages").page_slice
    items = list(range(10))
    out = {"got": [page_slice(items, 1, 3), page_slice(items, 2, 3), page_slice(items, 4, 3), page_slice(items, 5, 3),
                   page_slice(items, 1, 10), page_slice("abcdef", 2, 2), passcheck.raises(page_slice, items, 0, 3),
                   passcheck.raises(page_slice, items, 1, 0)]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
