"""What happened, one JSON object a line. Files are carried over from version to version and never written again:
a line with `"v": 5` holds milliseconds, one without seconds."""
import json
import os

from . import clock


def write(path, kind, took=None, **more):
    """Add a line. `took` is how long the thing took."""
    line = {"v": 5, "kind": kind, "at": clock.now(), **more}
    if took is not None:
        line["took"] = took
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")


def _line(text):
    line = json.loads(text)
    if line.pop("v", 4) < 5:
        for name in ("at", "took"):
            if name in line:
                line[name] = clock.from_seconds(line[name])
    return line


def read(path, since=0):
    """The lines from `since` on, oldest first."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = [_line(line) for line in f if line.strip()]
    return sorted((line for line in lines if line["at"] >= since), key=lambda line: line["at"])


def slowest(path):
    """The line that took longest, or None."""
    return max((line for line in read(path) if "took" in line), key=lambda line: line["took"], default=None)
