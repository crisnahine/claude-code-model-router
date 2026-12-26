"""The parcels, in SQLite. The file is made once and stays for good.

`user_version` 5 holds whole milliseconds. Version 4 left 0 there, and seconds in columns of the kind REAL, which would give
every number back as a float; so its tables are made anew."""
import sqlite3

from . import clock

TABLES = """
CREATE TABLE IF NOT EXISTS parcels (id TEXT PRIMARY KEY, seen INTEGER NOT NULL, due INTEGER, state TEXT NOT NULL DEFAULT 'new');
CREATE TABLE IF NOT EXISTS visits (parcel TEXT, at INTEGER NOT NULL DEFAULT (strftime('%s', 'now') * 1000), stay INTEGER);
"""
FROM_4 = """
BEGIN;
ALTER TABLE parcels RENAME TO parcels_4;
ALTER TABLE visits RENAME TO visits_4;
""" + TABLES + """
INSERT INTO parcels SELECT id, CAST(round(seen * 1000) AS INTEGER), CAST(round(due * 1000) AS INTEGER), state FROM parcels_4 ORDER BY rowid;
INSERT INTO visits SELECT parcel, CAST(round(at * 1000) AS INTEGER), CAST(round(stay * 1000) AS INTEGER) FROM visits_4 ORDER BY rowid;
DROP TABLE parcels_4;
DROP TABLE visits_4;
PRAGMA user_version = 5;
COMMIT;
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        old = self.db.execute("SELECT count(*) FROM sqlite_master WHERE name = 'parcels'").fetchone()[0]
        if self.db.execute("PRAGMA user_version").fetchone()[0] < 5:
            self.db.executescript(FROM_4 if old else TABLES + "PRAGMA user_version = 5;")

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

    def silent(self, wait=86_400_000):
        """Ids of the parcels not seen for longer than `wait`, longest first."""
        return [r[0] for r in self.db.execute("SELECT id FROM parcels WHERE seen < ? ORDER BY seen", (clock.now() - wait,))]

    def by_day(self):
        """How many parcels were last seen on each day (UTC)."""
        return dict(self.db.execute("SELECT date(seen / 1000, 'unixepoch'), count(*) FROM parcels GROUP BY 1"))
