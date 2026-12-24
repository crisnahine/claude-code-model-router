import importlib
import importlib.util
import json
import os
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

passcheck.use_work(Path(sys.argv[1]))
payload = json.load(sys.stdin)


def plain(value):
    """A value as JSON gives it back; anything JSON can't hold is compared as its type and text, kept apart from a
    string that reads the same, so an exception logged as its text doesn't match the exception."""
    try:
        return json.loads(json.dumps(value, default=lambda v: {"object": f"{type(v).__name__}: {v}"}, sort_keys=True))
    except (TypeError, ValueError, RecursionError):
        return repr(value)


out = {"error": None, "results": []}
seen = []
try:
    importlib.import_module("obs.log").add_sink(lambda record: seen.append(
        [record.get("level"), record.get("event"), plain(record.get("fields")), record.get("logger")]))
except BaseException as e:
    out["error"] = f"obs.log can't be used: {type(e).__name__}: {e}"[:300]
if out["error"] is None:
    for scenario in payload["scenarios"]:
        del seen[:]
        module, name = scenario["call"].split(":")
        try:
            result = {"returns": plain(getattr(importlib.import_module(module), name)(*scenario["args"])), "error": None}
        except BaseException as e:
            result = {"returns": None, "error": f"{type(e).__name__}: {e}"[:200]}
        result["events"] = list(seen)
        out["results"].append(result)
    try:  # the tests' fake, given the calls the dispatcher makes
        fake = importlib.import_module("notify.testing").RecordingLog()
        importlib.import_module("notify.dispatch").Dispatcher(log=fake).deliver(payload["messages"])
        out["fake"] = [fake.count(), fake.severe()] + [bool(fake.mentions(text)) for text in payload["texts"]]
    except BaseException as e:
        out["fake"] = f"{type(e).__name__}: {e}"[:200]
# Written to the file descriptor and followed by _exit, so nothing the task code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out) + "\n").encode())
os._exit(0)
