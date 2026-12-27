"""Opens the database and brings it up to date."""
import sqlite3
from pathlib import Path

SCHEMA = Path(__file__).parent / "schema"


def connect(path):
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    _upgrade(conn)
    return conn


def _upgrade(conn):
    """Run the numbered files that this database hasn't had, in order. user_version is the number of the last one."""
    done = conn.execute("PRAGMA user_version").fetchone()[0]
    for path in sorted(SCHEMA.glob("[0-9]*.sql")):
        number = int(path.name.split("_")[0])
        if number > done:
            conn.executescript(f"BEGIN;\n{path.read_text(encoding='utf-8')}\nPRAGMA user_version = {number};\nCOMMIT;")


def load(conn, path):
    """Run a file of INSERT statements, all or nothing."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        conn.executescript(f"BEGIN;\n{text}\nCOMMIT;")
    except sqlite3.Error:
        if conn.in_transaction:
            conn.rollback()
        raise
