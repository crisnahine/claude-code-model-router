"""What happened, one JSON object a line. Files are carried over from version to version and never written again."""
import json
import os

from . import clock


def write(path, kind, took=None, **more):
    """Add a line. `took` is how long the thing took."""
    line = {"kind": kind, "at": clock.now(), **more}
    if took is not None:
        line["took"] = took
    marked = os.path.exists(path) and '{"unit": "ms"}' in open(path, encoding="utf-8").read().splitlines()
    with open(path, "a", encoding="utf-8") as f:
        if not marked:
            f.write('{"unit": "ms"}\n')
        f.write(json.dumps(line) + "\n")


def _entry(text, old):
    """A line, in milliseconds. Those of version 4 are in seconds and have no `v`."""
    line = json.loads(text)
    if old:
        for name in ("at", "took"):
            if name in line:
                line[name] = clock.ms(line[name])
    return line


def read(path, since=0):
    """The lines from `since` on, oldest first."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        texts = [line.strip() for line in f if line.strip()]
    at = texts.index('{"unit": "ms"}') if '{"unit": "ms"}' in texts else len(texts)
    lines = [_entry(line, n < at) for n, line in enumerate(texts) if n != at]
    return sorted((line for line in lines if line["at"] >= since), key=lambda line: line["at"])


def slowest(path):
    """The line that took longest, or None."""
    return max((line for line in read(path) if "took" in line), key=lambda line: line["took"], default=None)
