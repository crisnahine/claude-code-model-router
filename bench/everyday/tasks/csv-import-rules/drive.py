"""Runs the work dir's importer on each case and prints what came out. It knows nothing of what should: check.py compares. The
payload is {"cases": [{"data": base64, "today": "2026-03-07", "store": [records]}]}."""
import sys

sys.dont_write_bytecode = True

import base64  # noqa: E402
import json  # noqa: E402
from datetime import date  # noqa: E402

sys.path.append(sys.argv[1])

from tradebook.importer import import_file  # noqa: E402
from tradebook.store import Store  # noqa: E402

out = []
for case in json.load(sys.stdin)["cases"]:
    store = Store(case["store"])
    try:
        result = import_file(base64.b64decode(case["data"]), store, date.fromisoformat(case["today"]))
        out.append(json.loads(json.dumps({"result": result, "store": store.all()})))
    except Exception as why:
        out.append({"error": repr(why)[:300]})
print(json.dumps(out))
