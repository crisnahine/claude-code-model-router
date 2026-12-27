"""The file of the book."""
import json
import os
from pathlib import Path

from rackbook.book import Book


def load(path, racks):
    """The book in a file, or an empty one if there is no file yet."""
    path = Path(path)
    if not path.exists():
        return Book(racks)
    data = json.loads(path.read_text(encoding="utf-8"))
    return Book(racks, data["bundles"], data["arms"], data["log"])


def save(path, book):
    """Written beside the old file and then put in its place, so that a screen never reads half a book."""
    path = Path(path)
    beside = path.with_name(path.name + ".new")
    data = {"bundles": book.bundles, "arms": book.arms, "log": book.log}
    beside.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(beside, path)
