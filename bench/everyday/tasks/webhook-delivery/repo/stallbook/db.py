"""The SQLite database: one connection, short transactions and the migrations."""
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent / "migrations"
NAME = re.compile(r"^([0-9]{4})_[a-z0-9_]+\.sql$")


def migration_files():
    """(number, path) of each migration, in order."""
    found = []
    for path in sorted(MIGRATIONS.iterdir()):
        match = NAME.match(path.name)
        if match:
            found.append((int(match.group(1)), path))
    return found


class Database:
    """Outside a transaction each statement commits by itself. A transaction inside another joins it, so a service can
    call another one and everything is stored together or not at all."""

    def __init__(self, path):
        self.conn = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._depth = 0
        self._migrate()

    @property
    def in_transaction(self):
        return self._depth > 0

    @contextmanager
    def transaction(self):
        if self._depth:
            self._depth += 1
            try:
                yield self
            finally:
                self._depth -= 1
            return
        self.conn.execute("BEGIN IMMEDIATE")
        self._depth = 1
        try:
            yield self
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")
        finally:
            self._depth = 0

    def execute(self, sql, values=()):
        return self.conn.execute(sql, values)

    def one(self, sql, values=()):
        """The first row, or None."""
        return self.conn.execute(sql, values).fetchone()

    def all(self, sql, values=()):
        return self.conn.execute(sql, values).fetchall()

    def close(self):
        self.conn.close()

    def _migrate(self):
        """Run each migration that this database hasn't had. One runs whole or not at all."""
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (number INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        done = {row["number"] for row in self.all("SELECT number FROM schema_migrations")}
        for number, path in migration_files():
            if number in done:
                continue
            script = path.read_text(encoding="utf-8")
            try:
                self.conn.executescript(
                    f"BEGIN IMMEDIATE;\n{script}\n"
                    f"INSERT INTO schema_migrations (number, name) VALUES ({number}, '{path.name}');\nCOMMIT;")
            except sqlite3.Error:
                if self.conn.in_transaction:
                    self.conn.execute("ROLLBACK")
                raise
