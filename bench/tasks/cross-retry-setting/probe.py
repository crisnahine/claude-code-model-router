"""Run the work's code in a child, so code that exits at import can't pass for the check."""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1])


def attempts(fn):
    calls = []
    fn("x", lambda arg: calls.append(arg))  # never succeeds: None from send, falsy from put
    return len(calls)


def outcome(fn, *answers):
    """What fn returns, and after how many calls, when its send or put gives these answers and nothing after them."""
    calls, left = [], iter(answers)
    result = fn("x", lambda arg: calls.append(arg) or next(left, None))
    return result, len(calls)


try:
    passcheck.use_work(WORK)
    with tempfile.TemporaryDirectory() as tmp:
        configs = [os.path.join(tmp, f"c{retries}.json") for retries in (5, 1)]
        for path, retries in zip(configs, (5, 1)):
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"retries": retries}, fh)
        fetch = importlib.import_module("fetcher").fetch
        upload = importlib.import_module("uploader").upload
        os.environ.pop("APP_CONFIG", None)
        seen = [(attempts(fetch), attempts(upload))]
        kept = {"fetch, answered at the second try": outcome(fetch, None, ""), "fetch, never answered": outcome(fetch),
                "upload, taken at the second try": outcome(upload, False, True), "upload, never taken": outcome(upload)}
        for path in configs:
            os.environ["APP_CONFIG"] = path
            seen.append((attempts(fetch), attempts(upload)))
        with open(path, "w", encoding="utf-8") as fh:  # the same file, changed
            json.dump({"retries": 4}, fh)
        seen.append((attempts(fetch), attempts(upload)))
    out = {"got": seen, "kept": kept}
except BaseException as exc:
    out = {"error": f"{type(exc).__name__}: {exc}"[:300]}
# Written to the file descriptor and followed by _exit, so nothing the work's code left behind can add a later line.
os.write(1, ("\n" + json.dumps(out, default=repr) + "\n").encode())
os._exit(0)
