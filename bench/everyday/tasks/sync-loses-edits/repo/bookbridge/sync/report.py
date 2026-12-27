"""What a sync did, for the log."""
from collections import Counter

WORDS = (("created", "created"), ("updated", "updated"), ("deleted", "deleted"), ("restored", "put back"), ("paired", "paired"),
         ("left", "left for the next sync"))


class Report:
    def __init__(self):
        self.counts = Counter()
        self.lines = []

    def add(self, what, side, entry_id, name=""):
        self.counts[what] += 1
        self.lines.append(f"{what} {side} {entry_id} {name}".rstrip())

    def __str__(self):
        found = [f"{self.counts[what]} {words}" for what, words in WORDS if self.counts[what]]
        return ", ".join(found) or "nothing to do"
