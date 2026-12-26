"""A copy of the store on disk: a folder with a CSV file for each table, as `coldbook copy` writes it."""
import csv
from pathlib import Path

from .. import schema
from .memory import MemoryBackend


def _value(kind, text):
    if text == "":
        return None
    return int(text) if kind == schema.NUMBER else text


class FolderBackend(MemoryBackend):
    def __init__(self, folder):
        folder = Path(folder)
        if not folder.is_dir():
            raise ValueError(f"no such folder: {folder}")
        self.folder = folder
        super().__init__({table: self._load(table) for table in schema.TABLES})

    def _load(self, table):
        path = self.folder / f"{table}.csv"
        if not path.is_file():
            return []
        kinds = schema.columns(table)
        with open(path, encoding="utf-8", newline="") as fh:
            return [{column: _value(kinds[column], text) for column, text in row.items()} for row in csv.DictReader(fh)]

    def _save(self, table):
        write_table(self.folder, table, sorted(self.tables[table].values(), key=lambda row: row["id"]))

    def put(self, table, row):
        super().put(table, row)
        self._save(table)

    def remove(self, table, row_id):
        super().remove(table, row_id)
        self._save(table)


def write_table(folder, table, rows):
    with open(Path(folder) / f"{table}.csv", "w", encoding="utf-8", newline="") as fh:
        out = csv.DictWriter(fh, list(schema.columns(table)), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
