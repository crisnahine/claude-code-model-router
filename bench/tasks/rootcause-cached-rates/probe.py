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
    pricing = importlib.import_module("pricing")
    rates = importlib.import_module("rates")
    sales = []
    for percent in (10, 25, 50, 10):
        sales.append((dict(pricing.sale_prices("eu", percent)), dict(pricing.price_list("eu"))))
    cached = [{"sku": r["sku"], "price": r["price"]} for r in rates.rate_table("eu")]
    out = {"got": [sales, cached, rates.LOADS.count("eu"), pricing.price_list("us")["lamp"]]}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
