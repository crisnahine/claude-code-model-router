"""The file that holds all cases (docs/data-files.md)."""
import json
import os
from pathlib import Path

from pigeonhole import case as cases


class Store:
    def __init__(self, path, following=1000, held=()):
        self.path = Path(path)
        self.following = following
        self._held = {one.number: one for one in held}

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(path, data["next"], [cases.from_dict(record) for record in data["cases"]])

    def save(self):
        data = {"next": self.following, "cases": [cases.to_dict(one) for one in self]}
        beside = self.path.with_name(self.path.name + ".new")
        beside.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(beside, self.path)

    def __iter__(self):
        return iter(sorted(self._held.values(), key=lambda one: int(one.number[3:])))

    def __len__(self):
        return len(self._held)

    def get(self, number):
        """The case with this number, however it's typed, or None."""
        return self._held.get(number.strip().upper())

    def add(self, one):
        """Give a case the next number and keep it."""
        one.number = f"WH-{self.following}"
        self.following += 1
        self._held[one.number] = one
        return one

    def drop(self, number):
        del self._held[number]
