"""The table service in memory, for tests and for a copy of the store on disk. It keeps to docs/store.md and counts the
calls it gets."""
import json

from .. import schema

MOST_IDS = 100
MOST_ROWS = 500
MOST_BYTES = 64 * 1024


class MemoryBackend:
    def __init__(self, tables=None):
        self.tables = {name: {} for name in schema.TABLES}
        for name, rows in (tables or {}).items():
            for row in rows:
                self.tables[name][row["id"]] = self._checked(name, row)
        self.calls = 0

    @staticmethod
    def _checked(table, row):
        unknown = set(row) - set(schema.columns(table))
        if unknown:
            raise ValueError(f"{table} has no column {', '.join(sorted(unknown))}")
        return {column: row.get(column) for column in schema.columns(table)}

    def read(self, table, ids):
        self.calls += 1
        if len(ids) > MOST_IDS:
            raise ValueError(f"{len(ids)} IDs in one read, and {MOST_IDS} is the most")
        rows = self.tables[table]
        return [dict(rows[row_id]) for row_id in sorted(set(ids)) if row_id in rows]

    def scan(self, table, index, low=None, high=None, limit=MOST_ROWS, after=None):
        self.calls += 1
        if index not in schema.indexes(table):
            raise ValueError(f"{table} has no index {index}")
        keys = sorted((row[index], row_id) for row_id, row in self.tables[table].items()
                      if row[index] is not None and (low is None or row[index] >= low)
                      and (high is None or row[index] <= high))
        if after is not None:
            last = tuple(json.loads(after))
            keys = [key for key in keys if key > last]
        page, size = [], 0
        for key in keys[:min(limit, MOST_ROWS)]:
            row = self.tables[table][key[1]]
            size += len(json.dumps(row))
            if page and size > MOST_BYTES:
                break
            page.append(dict(row))
        more = len(page) < len(keys)
        return page, json.dumps(keys[len(page) - 1]) if more else None

    def put(self, table, row):
        self.calls += 1
        self.tables[table][row["id"]] = self._checked(table, row)

    def remove(self, table, row_id):
        self.calls += 1
        self.tables[table].pop(row_id, None)
