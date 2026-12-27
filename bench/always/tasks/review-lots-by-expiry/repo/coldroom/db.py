"""The database file and its migrations."""
import sqlite3
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def connect(path=":memory:"):
    db = sqlite3.connect(str(path), timeout=10)
    db.row_factory = sqlite3.Row
    return db


def migrate(db, upto=None):
    """Run the migrations that this database hasn't had, each in a transaction of its own. Returns their names."""
    done = []
    for file in sorted(MIGRATIONS.glob("*.sql")):
        number = int(file.name[:4])
        if number <= db.execute("PRAGMA user_version").fetchone()[0] or (upto and number > upto):
            continue
        db.executescript(f"BEGIN;\n{file.read_text(encoding='utf-8')}\nPRAGMA user_version = {number};\nCOMMIT;")
        done.append(file.name)
    return done
