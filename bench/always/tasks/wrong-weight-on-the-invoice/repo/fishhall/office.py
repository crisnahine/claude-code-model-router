"""Opens the books: the newest snapshot, and then the journal from there on."""
import json
from pathlib import Path

from fishhall import journal, snapshots

EVERY = 250


class Books:
    """The hall as it is now, and how we got there."""

    def __init__(self, hall, events, start, vessels):
        self.hall = hall
        self.events = events  # the number of the last event
        self.start = start  # the event whose snapshot we began with, or 0
        self.vessels = vessels  # vessel's number -> name


def _read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def open_books(folder):
    folder = Path(folder)
    every = _read(folder / "settings.json", {}).get("snapshot_every", EVERY)
    hall, start = snapshots.newest(folder / "snapshots")
    last = start
    for event in journal.after(folder / "journal", start):
        hall.apply(event)
        last = event["seq"]
    if last - start >= every:
        snapshots.write(folder / "snapshots", hall, last)
    return Books(hall, last, start, _read(folder / "vessels.json", {}))
