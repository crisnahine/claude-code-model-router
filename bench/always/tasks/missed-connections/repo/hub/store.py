"""The file."""
import json
import os
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, state):
    """Written beside the old file first, so that nobody ever reads half of it."""
    path = Path(path)
    beside = path.with_name(path.name + ".new")
    beside.write_text(json.dumps(state, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(beside, path)
