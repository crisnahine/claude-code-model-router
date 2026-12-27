"""The store as the reports see it. docs/store.md says what a backend does with each of the calls made here."""

IDS_PER_READ = 100
ROWS_PER_PAGE = 500


class Store:
    def __init__(self, backend):
        self.backend = backend

    def read(self, table, row_id):
        """One row, or None where there is none with this ID."""
        rows = self.backend.read(table, [row_id])
        return rows[0] if rows else None

    def read_many(self, table, ids):
        """The rows with these IDs, as {ID: row}. An ID without a row isn't in it."""
        ids = sorted(set(ids))
        found = {}
        for start in range(0, len(ids), IDS_PER_READ):
            found.update((row["id"], row) for row in self.backend.read(table, ids[start:start + IDS_PER_READ]))
        return found

    def scan(self, table, index, low=None, high=None):
        """The rows whose value in `index` is from low to high, both included, in the order of that index."""
        rows, after = self.backend.scan(table, index, low, high, ROWS_PER_PAGE, None)
        rows = list(rows)
        while after is not None:
            page, after = self.backend.scan(table, index, low, high, ROWS_PER_PAGE, after)
            rows.extend(page)
        return rows

    def put(self, table, row):
        self.backend.put(table, row)

    def remove(self, table, row_id):
        self.backend.remove(table, row_id)
