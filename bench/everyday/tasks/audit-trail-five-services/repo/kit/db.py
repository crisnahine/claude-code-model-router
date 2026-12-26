"""SQLite, one database for each service.

`with db:` is a transaction: it commits at its end and rolls back on an exception. It doesn't nest. The end of an
inner one commits what the outer one has done so far.
"""
import sqlite3

COUNTERS = "CREATE TABLE IF NOT EXISTS counters (prefix TEXT PRIMARY KEY, last INTEGER NOT NULL)"


def connect(path, schema):
    """A connection to the database at `path`, with the tables of the file `schema`."""
    db = sqlite3.connect(str(path))
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    with open(schema, encoding="utf-8") as fh:
        db.executescript(fh.read())
    with db:
        db.execute(COUNTERS)
    return db


def new_id(db, prefix):
    """The next id, such as P-1042. Call it inside the transaction that uses it."""
    row = db.execute("SELECT last FROM counters WHERE prefix = ?", (prefix,)).fetchone()
    number = (row["last"] if row else 1000) + 1
    db.execute("INSERT OR REPLACE INTO counters (prefix, last) VALUES (?, ?)", (prefix, number))
    return f"{prefix}-{number}"
