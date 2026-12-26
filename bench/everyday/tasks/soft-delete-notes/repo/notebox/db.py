"""Opens the database and brings it up to date."""
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from notebox.errors import NoteboxError

MIGRATIONS = Path(__file__).resolve().parent / "migrations"


def migrations():
    """The migrations in their order, each as its number and its file."""
    found = {}
    for path in sorted(MIGRATIONS.glob("*.sql")):
        number = int(re.match(r"\d{4}", path.name).group())
        if number in found:
            raise NoteboxError(f"two migrations have the number {number:04d}")
        found[number] = path
    return sorted(found.items())


def migrate(db):
    """Runs what this database hasn't had yet. Its user_version is the number of the last one that ran."""
    done = db.execute("PRAGMA user_version").fetchone()[0]
    for number, path in migrations():
        if number > done:
            db.executescript(f"BEGIN;\n{path.read_text(encoding='utf-8')}\nPRAGMA user_version = {number};\nCOMMIT;")


def connect(path):
    db = sqlite3.connect(str(path), isolation_level=None, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    migrate(db)
    return db


@contextmanager
def transaction(db):
    """All of it or nothing. Used inside another one, it belongs to that one."""
    if db.in_transaction:
        yield db
        return
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")
