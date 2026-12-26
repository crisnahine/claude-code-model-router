"""The parcels, in SQLite. The file is made once and stays for good."""
import sqlite3

from . import clock

TABLES = """
CREATE TABLE IF NOT EXISTS parcels (id TEXT PRIMARY KEY, seen REAL NOT NULL, due REAL, state TEXT NOT NULL DEFAULT 'new');
CREATE TABLE IF NOT EXISTS visits (parcel TEXT, at REAL NOT NULL DEFAULT (strftime('%s', 'now')), stay REAL);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript(TABLES)

    def seen(self, parcel, due=None):
        """The parcel was seen now, and is to arrive at `due`."""
        self.db.execute("INSERT INTO parcels (id, seen, due) VALUES (?, ?, ?) ON CONFLICT (id) DO UPDATE SET seen = excluded.seen, "
                        "due = coalesce(excluded.due, due)", (parcel, clock.now(), due))
        self.db.commit()

    def get(self, parcel):
        """`{"id", "seen", "due", "state"}` or None."""
        row = self.db.execute("SELECT id, seen, due, state FROM parcels WHERE id = ?", (parcel,)).fetchone()
        return dict(zip(("id", "seen", "due", "state"), row)) if row else None

    def visit(self, parcel, stay):
        """The parcel lay in a depot for `stay`, until now."""
        self.db.execute("INSERT INTO visits VALUES (?, ?, ?)", (parcel, clock.now(), stay))
        self.db.commit()

    def lay(self, parcel):
        """How long the parcel lay in depots, all visits together."""
        return self.db.execute("SELECT coalesce(sum(stay), 0) FROM visits WHERE parcel = ?", (parcel,)).fetchone()[0]

    def silent(self, wait=86400):
        """Ids of the parcels not seen for longer than `wait`, longest first."""
        return [r[0] for r in self.db.execute("SELECT id FROM parcels WHERE seen < ? ORDER BY seen", (clock.now() - wait,))]

    def by_day(self):
        """How many parcels were last seen on each day (UTC)."""
        return dict(self.db.execute("SELECT date(seen, 'unixepoch'), count(*) FROM parcels GROUP BY 1"))
