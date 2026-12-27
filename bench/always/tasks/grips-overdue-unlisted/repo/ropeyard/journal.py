"""The journal: a file for each month, with a line for each entry. docs/journal.md says what they mean."""
import json
from pathlib import Path

from ropeyard.times import month_of


class Journal:
    def __init__(self, folder):
        self.folder = Path(folder)

    def months(self):
        return sorted(path.stem for path in self.folder.glob("*.jsonl"))

    def read(self, month):
        """The entries of a month in the order in which they count."""
        with open(self.folder / f"{month}.jsonl", encoding="utf-8") as lines:
            return sorted((json.loads(line) for line in lines if line.strip()), key=lambda entry: (entry["at"], entry["seq"]))

    def all(self):
        return [entry for month in self.months() for entry in self.read(month)]

    def last_seq(self):
        return max((entry["seq"] for entry in self.all()), default=0)

    def append(self, entry):
        """Files an entry under the month in which it happened, and returns its number."""
        numbered = {"seq": self.last_seq() + 1, **entry}
        self.folder.mkdir(parents=True, exist_ok=True)
        with open(self.folder / f"{month_of(entry['at'])}.jsonl", "a", encoding="utf-8") as out:
            out.write(json.dumps(numbered, ensure_ascii=False) + "\n")
        return numbered["seq"]
