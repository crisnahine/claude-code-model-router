"""The database: opening it, bringing its schema up to date, and transactions."""
import contextlib
import sqlite3
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent / "migrations"


def connect(path):
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate(conn, upto=None):
    """Runs the migrations that this database hasn't had, in order, and returns their names."""
    conn.execute("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY)")
    had = {row["name"] for row in conn.execute("SELECT name FROM migrations")}
    ran = []
    for path in sorted(MIGRATIONS.glob("*.sql")):
        if path.stem in had or (upto is not None and path.stem > upto):
            continue
        conn.executescript("BEGIN;\n" + path.read_text(encoding="utf-8") + "\nCOMMIT;")
        conn.execute("INSERT INTO migrations (name) VALUES (?)", (path.stem,))
        ran.append(path.stem)
    return ran


@contextlib.contextmanager
def transaction(conn):
    """Commits at the end, or rolls back when an exception leaves the block. Takes the write lock at the start."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
