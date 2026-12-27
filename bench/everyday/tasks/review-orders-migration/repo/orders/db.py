"""The connection. psycopg is imported late, so that everything else can be used without a database."""
from contextlib import contextmanager
from typing import Any, Iterator


class Database:
    def __init__(self, connection: Any, row_factory: Any = None) -> None:
        self._connection = connection
        self._row_factory = row_factory

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        """A cursor whose rows are dicts. Everything done with it is committed together, or not at all."""
        with self._connection.transaction():
            with self._connection.cursor(row_factory=self._row_factory) as cur:
                yield cur


def connect(url: str) -> Database:
    import psycopg
    from psycopg.rows import dict_row

    return Database(psycopg.connect(url, autocommit=True, options="-c timezone=UTC"), dict_row)
