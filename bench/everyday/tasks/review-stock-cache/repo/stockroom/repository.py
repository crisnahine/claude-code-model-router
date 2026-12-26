"""The SQLite tables. A View reads one state of them, a Transaction also writes.

Each thread has a connection of its own. The file is in WAL mode, so a reader sees the last commit and never waits.
"""
import sqlite3
import threading
from contextlib import contextmanager

from stockroom.errors import StorageUnavailable
from stockroom.models import Item

SCHEMA = """
CREATE TABLE IF NOT EXISTS item (
    sku TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('item', 'kit')),
    supplier TEXT NOT NULL, reorder_point INTEGER NOT NULL, weight_grams INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS stock (
    sku TEXT NOT NULL REFERENCES item (sku), warehouse TEXT NOT NULL,
    on_hand INTEGER NOT NULL DEFAULT 0, reserved INTEGER NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    PRIMARY KEY (sku, warehouse)
);
CREATE TABLE IF NOT EXISTS safety (
    sku TEXT NOT NULL REFERENCES item (sku), channel TEXT NOT NULL, quantity INTEGER NOT NULL,
    PRIMARY KEY (sku, channel)
);
CREATE TABLE IF NOT EXISTS kit_part (
    kit TEXT NOT NULL REFERENCES item (sku), part TEXT NOT NULL REFERENCES item (sku), quantity INTEGER NOT NULL,
    PRIMARY KEY (kit, part)
);
CREATE INDEX IF NOT EXISTS kit_part_by_part ON kit_part (part);
CREATE TABLE IF NOT EXISTS reservation (
    order_number TEXT NOT NULL, sku TEXT NOT NULL REFERENCES item (sku), warehouse TEXT NOT NULL,
    quantity INTEGER NOT NULL, PRIMARY KEY (order_number, sku)
);
CREATE TABLE IF NOT EXISTS movement (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, sku TEXT NOT NULL, warehouse TEXT NOT NULL,
    delta INTEGER NOT NULL, reason TEXT NOT NULL
);
"""


class View:
    """Reads. All reads of one View see the same state of the tables."""

    def __init__(self, connection):
        self._connection = connection

    def _all(self, sql, *values):
        return self._connection.execute(sql, values).fetchall()

    def item(self, sku):
        rows = self._all("SELECT sku, name, kind, supplier, reorder_point, weight_grams FROM item WHERE sku = ?", sku)
        return Item(*rows[0]) if rows else None

    def items(self):
        return [Item(*row) for row in self._all(
            "SELECT sku, name, kind, supplier, reorder_point, weight_grams FROM item ORDER BY sku")]

    def counts(self, sku, warehouse):
        """(on_hand, reserved); (0, 0) for an item that never lay in this warehouse."""
        rows = self._all("SELECT on_hand, reserved FROM stock WHERE sku = ? AND warehouse = ?", sku, warehouse)
        return rows[0] if rows else (0, 0)

    def safety(self, sku, channel):
        rows = self._all("SELECT quantity FROM safety WHERE sku = ? AND channel = ?", sku, channel)
        return rows[0][0] if rows else 0

    def parts_of(self, kit):
        return self._all("SELECT part, quantity FROM kit_part WHERE kit = ? ORDER BY part", kit)

    def kits_with(self, part):
        return tuple(row[0] for row in self._all("SELECT kit FROM kit_part WHERE part = ? ORDER BY kit", part))

    def reservations(self, order):
        return self._all("SELECT sku, warehouse, quantity FROM reservation WHERE order_number = ? ORDER BY sku", order)

    def movements(self, sku, limit):
        return self._all("SELECT at, warehouse, delta, reason FROM movement WHERE sku = ? ORDER BY id DESC LIMIT ?",
                         sku, limit)


class Transaction(View):
    """Reads and writes. What it wrote is there for others once the `with` block of `transaction()` is left."""

    def _run(self, sql, *values):
        self._connection.execute(sql, values)

    def save_item(self, item):
        self._run("INSERT INTO item (sku, name, kind, supplier, reorder_point, weight_grams) VALUES (?, ?, ?, ?, ?, ?) "
                  "ON CONFLICT (sku) DO UPDATE SET name = excluded.name, supplier = excluded.supplier, "
                  "reorder_point = excluded.reorder_point, weight_grams = excluded.weight_grams",
                  item.sku, item.name, item.kind, item.supplier, item.reorder_point, item.weight_grams)

    def add_on_hand(self, sku, warehouse, delta):
        self._run("INSERT INTO stock (sku, warehouse, on_hand) VALUES (?, ?, ?) "
                  "ON CONFLICT (sku, warehouse) DO UPDATE SET on_hand = on_hand + excluded.on_hand",
                  sku, warehouse, delta)

    def set_on_hand(self, sku, warehouse, on_hand):
        self._run("INSERT INTO stock (sku, warehouse, on_hand) VALUES (?, ?, ?) "
                  "ON CONFLICT (sku, warehouse) DO UPDATE SET on_hand = excluded.on_hand", sku, warehouse, on_hand)

    def add_reserved(self, sku, warehouse, delta):
        self._run("UPDATE stock SET reserved = reserved + ? WHERE sku = ? AND warehouse = ?", delta, sku, warehouse)

    def add_reservation(self, order, sku, warehouse, quantity):
        self._run("INSERT INTO reservation (order_number, sku, warehouse, quantity) VALUES (?, ?, ?, ?)",
                  order, sku, warehouse, quantity)

    def delete_reservations(self, order):
        self._run("DELETE FROM reservation WHERE order_number = ?", order)

    def set_safety(self, sku, channel, quantity):
        self._run("INSERT INTO safety (sku, channel, quantity) VALUES (?, ?, ?) "
                  "ON CONFLICT (sku, channel) DO UPDATE SET quantity = excluded.quantity", sku, channel, quantity)

    def replace_parts(self, kit, parts):
        self._run("DELETE FROM kit_part WHERE kit = ?", kit)
        for part, quantity in parts:
            self._run("INSERT INTO kit_part (kit, part, quantity) VALUES (?, ?, ?)", kit, part, quantity)

    def log_movement(self, at, sku, warehouse, delta, reason):
        self._run("INSERT INTO movement (at, sku, warehouse, delta, reason) VALUES (?, ?, ?, ?, ?)",
                  at.isoformat(timespec="seconds"), sku, warehouse, delta, reason)


class Repository:
    def __init__(self, path):
        self._path = str(path)
        self._local = threading.local()

    def _connection(self):
        connection = getattr(self._local, "connection", None)
        if connection is None:
            connection = sqlite3.connect(self._path, timeout=5.0, isolation_level=None)
            self._local.connection = connection
        return connection

    def create_schema(self):
        with self._errors():
            connection = self._connection()
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)

    @contextmanager
    def _errors(self):
        try:
            yield
        except sqlite3.OperationalError as error:
            raise StorageUnavailable(str(error)) from error

    @contextmanager
    def snapshot(self):
        """A View of the last commit; within a transaction of this thread, a View of that transaction."""
        with self._errors():
            connection = self._connection()
            if connection.in_transaction:
                yield View(connection)
                return
            connection.execute("BEGIN")
            try:
                yield View(connection)
            finally:
                connection.execute("ROLLBACK")

    @contextmanager
    def transaction(self):
        """Commits when the block ends, and rolls back when it raises."""
        with self._errors():
            connection = self._connection()
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield Transaction(connection)
                connection.execute("COMMIT")
            except BaseException:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise
