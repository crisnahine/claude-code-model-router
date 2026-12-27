"""What happened, one JSON object a line. Files are carried over from version to version and never written again."""
import json
import os

from . import clock


def write(path, kind, took=None, **more):
    """Add a line. `took` is how long the thing took."""
    line = {"kind": kind, "at": round(clock.now(), 3), **more}
    if took is not None:
        line["took"] = round(took, 3)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")


def read(path, since=0):
    """The lines from `since` on, oldest first."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = [json.loads(line) for line in f if line.strip()]
    return sorted((line for line in lines if line["at"] >= since), key=lambda line: line["at"])


def slowest(path):
    """The line that took longest, or None."""
    return max((line for line in read(path) if "took" in line), key=lambda line: line["took"], default=None)
