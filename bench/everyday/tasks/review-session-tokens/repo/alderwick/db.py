"""Opening the database, its schema, and transactions."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

_FILES = Path(__file__).resolve().parent / "migrations"


def open_database(path):
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate(conn):
    """Runs the migrations that this database hasn't had yet."""
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)")
    done = {name for (name,) in conn.execute("SELECT name FROM schema_migrations")}
    for file in sorted(_FILES.glob("*.sql")):
        if file.name not in done:
            conn.executescript(f"BEGIN;\n{file.read_text(encoding='utf-8')}\nCOMMIT;")
            conn.execute("INSERT INTO schema_migrations VALUES (?)", (file.name,))


@contextmanager
def transaction(conn):
    """All of the block or nothing: commits at its end, rolls back when an exception leaves it."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
