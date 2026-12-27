"""The book as a whole: the lifts and parts that there are, the journal and the snapshots."""
import json
from pathlib import Path

from ropeyard import times
from ropeyard.errors import BookError
from ropeyard.journal import Journal
from ropeyard.snapshots import Snapshots


class Book:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.journal = Journal(self.folder / "journal")
        self.snapshots = Snapshots(self.folder / "snapshots")
        self.lifts = self._table("lifts")
        self.parts = self._table("parts")
        self.kinds = self._table("kinds")

    def _table(self, name):
        try:
            return json.loads((self.folder / f"{name}.json").read_text(encoding="utf-8"))
        except OSError as error:
            raise BookError(f"there is no book in {self.folder}: {error.strerror}") from None

    def state(self, until):
        """Where everything stood at a moment."""
        month, state = self.snapshots.newest(until)
        entries = []
        for later in self.journal.months():
            if (month is None or later > month) and later <= times.month_of(until):
                entries += [entry for entry in self.journal.read(later) if entry["at"] <= until]
        return state.replay(entries)

    def history(self, part, until):
        """The entries about a part, without those that were voided."""
        everything = self.journal.all()
        voided = {entry["entry"] for entry in everything if entry["kind"] == "void"}
        return [entry for entry in everything if entry.get("part") == part and entry["at"] <= until and entry["seq"] not in voided]

    def enter(self, entry):
        if entry["kind"] == "void":
            entries = {old["seq"]: old for old in self.journal.all()}
            if entry["entry"] not in entries:
                raise BookError(f"there is no entry {entry['entry']}")
            if entries[entry["entry"]]["kind"] == "void":
                raise BookError("a void can't be voided, enter the thing again")
        if entry.get("lift", None) not in {None, *self.lifts}:
            raise BookError(f"there is no lift {entry['lift']!r}, only {', '.join(self.lifts)}")
        if entry.get("part", None) not in {None, *self.parts}:
            raise BookError(f"there is no part {entry['part']!r}")
        return self.journal.append(entry)

    def close_month(self, month):
        self.snapshots.write(month, self.journal.last_seq(), self.state(times.end_of(month)))
