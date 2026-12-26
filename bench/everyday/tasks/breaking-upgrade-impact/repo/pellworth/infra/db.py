"""One thin layer over psycopg. Rows come back as dicts."""
import contextlib
from typing import Any, Dict, Iterator, List, Optional

from pellworth.infra import settings

_connection = None


def connection():
    global _connection
    if _connection is None or _connection.closed:
        import psycopg
        from psycopg.rows import dict_row

        _connection = psycopg.connect(settings.DATABASE_URL, row_factory=dict_row, autocommit=True)
    return _connection


def query(sql: str, *args: Any) -> List[Dict[str, Any]]:
    with connection().cursor() as cursor:
        cursor.execute(sql, args)
        return cursor.fetchall()


def one(sql: str, *args: Any) -> Optional[Dict[str, Any]]:
    rows = query(sql, *args)
    return rows[0] if rows else None


def execute(sql: str, *args: Any) -> int:
    with connection().cursor() as cursor:
        cursor.execute(sql, args)
        return cursor.rowcount


@contextlib.contextmanager
def transaction() -> Iterator[None]:
    with connection().transaction():
        yield
