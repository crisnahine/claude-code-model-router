"""The database: one SQLite file with the tables of schema.sql."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")
COLUMNS = {
    "customers": ("number", "name", "town", "phone", "berth"),
    "jobs": ("number", "customer", "boat", "work", "status", "opened", "due", "finished", "quarters"),
    "parts": ("number", "name", "supplier", "shelf", "stock", "minimum", "price"),
    "used_parts": ("job", "part", "count"),
    "invoices": ("number", "job", "issued", "total", "paid"),
}


def connect(path=":memory:"):
    db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA.read_text(encoding="utf-8"))
    return db


@contextmanager
def transaction(db):
    """All of it or nothing."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def load(db, tables):
    """Put rows into empty tables: {table: [[value, ...], ...]} with the values in the order of COLUMNS."""
    with transaction(db):
        for table, columns in COLUMNS.items():
            marks = ", ".join("?" * len(columns))
            db.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})", tables.get(table, []))


def dump(db):
    """The other way round, as `slipway backup` writes it."""
    return {
        table: [list(row) for row in db.execute(f"SELECT {', '.join(columns)} FROM {table} ORDER BY rowid")]
        for table, columns in COLUMNS.items()
    }


def write(tables, path):
    """A backup as JSON with one row on each line, so that two backups can be compared with diff."""
    blocks = []
    for table, rows in tables.items():
        lines = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in rows)
        blocks.append(f'"{table}": [\n{lines}\n]' if rows else f'"{table}": []')
    Path(path).write_text("{\n" + ",\n".join(blocks) + "\n}\n", encoding="utf-8")
