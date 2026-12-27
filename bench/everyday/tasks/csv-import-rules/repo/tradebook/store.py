"""The register: every customer by number, in memory, and one JSON file."""
import json
import os

from tradebook.record import check_shape


class Store:
    """Hands out copies and takes in copies, so nothing changes in the register but through put."""

    def __init__(self, records=(), path=None):
        self.path = path
        self._records = {}
        for record in records:
            self.put(record)

    @classmethod
    def load(cls, path):
        """The register in a file. A file that isn't there is an empty register."""
        try:
            with open(path, encoding="utf-8") as file:
                return cls(json.load(file)["customers"], path)
        except FileNotFoundError:
            return cls((), path)

    def save(self, path=None):
        """Write the file whole, next to the old one, and then put it in its place."""
        path = path or self.path
        beside = f"{path}.new"
        with open(beside, "w", encoding="utf-8", newline="\n") as file:
            file.write('{"customers": [\n')
            file.write(",\n".join(json.dumps(record, ensure_ascii=False) for record in self.all()))
            file.write("\n]}\n")
        os.replace(beside, path)

    def get(self, ref):
        """The customer with this number, or None."""
        record = self._records.get(ref)
        return dict(record) if record else None

    def put(self, record):
        """Add a customer, or replace the one with the same number."""
        self._records[record["ref"]] = dict(check_shape(record))

    def all(self):
        """All customers, by number."""
        return [dict(self._records[ref]) for ref in sorted(self._records)]

    def __contains__(self, ref):
        return ref in self._records

    def __len__(self):
        return len(self._records)
