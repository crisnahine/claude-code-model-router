"""flaky: asks to be run again unless its payload says ok."""
from ..errors import Retry

KIND = "flaky"
SAMPLE = {"ok": True}


def run(sched, job):
    if not job["payload"].get("ok"):
        raise Retry("not ready")
    return {"kind": KIND}
