"""The SQLite file."""
import contextlib
import sqlite3
import threading
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent / "schema.sql"


class Store:
    """One connection. The lock is there for the mailer, which runs in a thread beside the server."""

    def __init__(self, path=":memory:"):
        self.path = path
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.lock = threading.RLock()

    def create(self):
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))

    def all(self, sql, *values):
        with self.lock:
            return [dict(row) for row in self.db.execute(sql, values)]

    def one(self, sql, *values):
        """The first row as a dict, or None."""
        rows = self.all(sql, *values)
        return rows[0] if rows else None

    def run(self, sql, *values):
        """Runs a statement and returns the id of the row that it put in."""
        with self.lock:
            return self.db.execute(sql, values).lastrowid

    @contextlib.contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")
