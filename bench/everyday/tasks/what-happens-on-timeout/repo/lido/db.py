"""The database, reduced to what the services need: rows as dicts, found by their columns.

tests/fakes.py has the same interface in memory.
"""
import json
from contextlib import contextmanager

from lido.errors import NotFound


class Transaction:
    """What happens between two points in time, on one connection."""

    def __init__(self, cursor):
        self._cursor = cursor

    def insert(self, table: str, **values) -> int:
        names = ", ".join(values)
        marks = ", ".join(["%s"] * len(values))
        self._cursor.execute(f"INSERT INTO {table} ({names}) VALUES ({marks}) RETURNING id", _plain(values.values()))
        return self._cursor.fetchone()["id"]

    def update(self, table: str, row_id: int, **values) -> None:
        sets = ", ".join(f"{name} = %s" for name in values)
        self._cursor.execute(f"UPDATE {table} SET {sets} WHERE id = %s", _plain(values.values()) + [row_id])
        if self._cursor.rowcount != 1:
            raise NotFound(f"{table} {row_id}")

    def get(self, table: str, row_id: int) -> dict:
        """The row, locked until the transaction ends. NotFound if there is none."""
        self._cursor.execute(f"SELECT * FROM {table} WHERE id = %s FOR UPDATE", [row_id])
        row = self._cursor.fetchone()
        if row is None:
            raise NotFound(f"{table} {row_id}")
        return dict(row)

    def find(self, table: str, **where) -> list:
        """The rows that have all of these values, oldest first."""
        test = " AND ".join(f"{name} = %s" for name in where) or "true"
        self._cursor.execute(f"SELECT * FROM {table} WHERE {test} ORDER BY id", _plain(where.values()))
        return [dict(row) for row in self._cursor.fetchall()]


class Database:
    """A pool of connections to PostgreSQL."""

    def __init__(self, dsn: str, size: int = 12):
        import psycopg2.extras
        import psycopg2.pool
        self._pool = psycopg2.pool.ThreadedConnectionPool(2, size, dsn, cursor_factory=psycopg2.extras.RealDictCursor)

    @contextmanager
    def transaction(self):
        """A transaction on a connection of its own, whatever else is open. It commits at the end of the block, and rolls
        back when an exception leaves it."""
        connection = self._pool.getconn()
        try:
            with connection.cursor() as cursor:
                yield Transaction(cursor)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            self._pool.putconn(connection)


def _plain(values) -> list:
    return [json.dumps(value) if isinstance(value, (dict, list)) else value for value in values]
