"""Reads the journal. docs/journal.md says how it is written."""
import json


def segments(folder):
    return sorted(folder.glob("*.jsonl"))


def _first(path):
    """The number of the first event in a file, or None while it is empty."""
    with open(path, encoding="utf-8") as file:
        line = file.readline()
    return json.loads(line)["seq"] if line.endswith("\n") else None


def after(folder, seq):
    """The events behind number `seq`, in their order. Files that hold older ones alone aren't read."""
    paths = [(path, _first(path)) for path in segments(folder)]
    paths = [(path, first) for path, first in paths if first is not None]
    for n, (path, _) in enumerate(paths):
        if n + 1 < len(paths) and paths[n + 1][1] <= seq + 1:
            continue
        with open(path, encoding="utf-8") as file:
            for line in file:
                if not line.endswith("\n"):
                    break  # still being written
                event = json.loads(line)
                if event["seq"] > seq:
                    yield event
