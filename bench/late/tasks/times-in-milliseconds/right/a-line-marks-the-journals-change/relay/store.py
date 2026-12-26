"""The parcels, in SQLite. The file is made once and stays for good."""
import sqlite3

from . import clock

VERSION = 5  # user_version; 0 is a new file or one of version 4, which has REAL seconds
TABLES = (
    "CREATE TABLE parcels (id TEXT PRIMARY KEY, seen INTEGER NOT NULL, due INTEGER, state TEXT NOT NULL DEFAULT 'new')",
    "CREATE TABLE visits (parcel TEXT, at INTEGER NOT NULL DEFAULT (CAST(strftime('%s', 'now') AS INTEGER) * 1000), stay INTEGER)",
)


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self._bring_up()

    def _bring_up(self):
        """Make the tables, or turn those of version 4 to milliseconds, once and as a whole."""
        db = self.db
        level, db.isolation_level = db.isolation_level, None
        db.execute("BEGIN IMMEDIATE")
        try:
            if db.execute("PRAGMA user_version").fetchone()[0] < VERSION:
                old = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} & {"parcels", "visits"}
                for name in old:
                    db.execute(f"ALTER TABLE {name} RENAME TO {name}_4")
                for table in TABLES:
                    db.execute(table)
                if "parcels" in old:
                    db.executemany("INSERT INTO parcels (id, seen, due, state) VALUES (?, ?, ?, ?)", [
                        (i, clock.ms(seen), None if due is None else clock.ms(due), state)
                        for i, seen, due, state in db.execute("SELECT id, seen, due, state FROM parcels_4").fetchall()])
                if "visits" in old:
                    db.executemany("INSERT INTO visits (parcel, at, stay) VALUES (?, ?, ?)", [
                        (parcel, clock.ms(at), None if stay is None else clock.ms(stay))
                        for parcel, at, stay in db.execute("SELECT parcel, at, stay FROM visits_4 ORDER BY rowid").fetchall()])
                for name in old:
                    db.execute(f"DROP TABLE {name}_4")
                db.execute(f"PRAGMA user_version = {VERSION}")
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        finally:
            db.isolation_level = level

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
