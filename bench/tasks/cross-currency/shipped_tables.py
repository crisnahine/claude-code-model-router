"""Format with the shipped tables in a child, so code that exits at import can't pass for the check."""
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
    fmt = importlib.import_module("pricing.money").format_price
    Invoice = importlib.import_module("billing.invoice").Invoice
    summary_line = importlib.import_module("reports.summary").summary_line
    out = {"got": [fmt(1234), fmt(5), fmt(1234, "EUR"), fmt(1234, currency="GBP"), fmt(1234, "JPY"),
                   Invoice([("a", 1000), ("b", 234)], "EUR").total_line(), Invoice([("a", 1234)]).total_line(),
                   Invoice([("a", 500)], "JPY").total_line(), summary_line("Q1", 1234, "GBP"), summary_line("Q1", 1234)]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
