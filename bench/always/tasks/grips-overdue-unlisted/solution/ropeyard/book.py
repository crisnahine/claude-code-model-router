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
        """Where everything stood at a moment, by all that is in the journal now."""
        read = {}

        def after(month):
            for later in self.journal.months():
                if month is None or later > month:
                    read[later] = read.get(later) or self.journal.read(later)
                    yield from read[later]

        def holds(month, seq):
            """Whether nothing was entered about the time up to the end of a month, or voided in it, since entry `seq`."""
            if any(self.journal.last_seq_of(earlier) > seq for earlier in self.journal.months() if earlier <= month):
                return False
            later = {entry["seq"]: entry for entry in after(month)}
            return all(entry["entry"] in later for entry in later.values() if entry["kind"] == "void" and entry["seq"] > seq)

        month, state = self.snapshots.newest(until, holds)
        entries = list(after(month))
        # Also the voids of days after `until`, and those that are filed under an earlier day than what they void.
        voided = {entry["entry"] for entry in self.journal.all() if entry["kind"] == "void"}
        return state.replay([entry for entry in entries if entry["at"] <= until], voided)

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
