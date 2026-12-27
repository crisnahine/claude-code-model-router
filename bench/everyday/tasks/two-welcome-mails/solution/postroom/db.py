"""The SQLite file."""
import contextlib
import sqlite3

TABLES = """
CREATE TABLE IF NOT EXISTS customers (
    email TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    signed_up_at REAL NOT NULL,
    closed_at REAL,
    opted_out_at REAL
);
CREATE TABLE IF NOT EXISTS mails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    email TEXT NOT NULL,
    subject TEXT NOT NULL,
    text TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'ready',  -- ready, held, sent, buried, expired or skipped
    tries INTEGER NOT NULL DEFAULT 0,  -- failed tries
    taken INTEGER NOT NULL DEFAULT 0,  -- how often a worker took it
    queued_at REAL NOT NULL,
    ready_at REAL NOT NULL,
    useless_after REAL,
    held_by TEXT,
    held_until REAL,
    ended_at REAL,
    reason TEXT
);
CREATE INDEX IF NOT EXISTS mails_by_state ON mails (state, ready_at);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mail INTEGER NOT NULL,
    kind TEXT NOT NULL,
    email TEXT NOT NULL,
    relay_id TEXT NOT NULL,
    sent_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS history_by_email ON history (email);
CREATE TABLE IF NOT EXISTS workers (
    name TEXT PRIMARY KEY,
    seen_at REAL NOT NULL
);
"""


class Database:
    def __init__(self, path):
        self.connection = sqlite3.connect(str(path), isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(TABLES)

    @contextlib.contextmanager
    def transaction(self):
        """All of it or nothing. A transaction inside another one is part of the outer one."""
        if self.connection.in_transaction:
            yield
            return
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        self.connection.execute("COMMIT")

    def run(self, sql: str, *values) -> int:
        """Runs one statement and gives the number of rows that it changed."""
        return self.connection.execute(sql, values).rowcount

    def rows(self, sql: str, *values) -> list:
        return [dict(row) for row in self.connection.execute(sql, values)]

    def one(self, sql: str, *values):
        found = self.rows(sql, *values)
        return found[0] if found else None
