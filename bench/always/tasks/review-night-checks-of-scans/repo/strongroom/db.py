"""The database: opening it, bringing it up to date, and transactions."""
import contextlib
import sqlite3
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent / "migrations"


def connect(path):
    conn = sqlite3.connect(str(path), timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    return conn


def migrate(conn, upto=None):
    """Runs the migrations that this database hasn't had, in order. user_version is the number of the last one."""
    done = conn.execute("PRAGMA user_version").fetchone()[0]
    for path in sorted(MIGRATIONS.glob("*.sql")):
        number = int(path.name[:4])
        if number > done and (upto is None or number <= upto):
            conn.executescript(f"BEGIN;\n{path.read_text(encoding='utf-8')}\nPRAGMA user_version = {number};\nCOMMIT;")


@contextlib.contextmanager
def transaction(conn):
    """Commits at the end, or rolls back when an exception leaves the block."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
