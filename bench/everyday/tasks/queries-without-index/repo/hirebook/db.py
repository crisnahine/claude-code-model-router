"""The connection, and the few helpers that every query module uses."""
from contextlib import contextmanager

from hirebook import config


@contextmanager
def connect(job=False):
    """One connection and one transaction: committed at the end, rolled back when something raises."""
    import psycopg
    from psycopg.rows import dict_row

    timeout = config.statement_timeout_ms(job)
    with psycopg.connect(config.dsn(), row_factory=dict_row, options=f"-c statement_timeout={timeout}") as conn:
        yield conn


def fetch_all(conn, sql, params=None):
    return conn.execute(sql, params or {}).fetchall()


def fetch_one(conn, sql, params=None):
    return conn.execute(sql, params or {}).fetchone()


def execute(conn, sql, params=None):
    """Run a statement that changes rows and say how many it changed."""
    return conn.execute(sql, params or {}).rowcount


def _escape(text):
    for special in ("\\", "%", "_"):
        text = text.replace(special, "\\" + special)
    return text


def starts_with(text):
    return _escape(text) + "%"


def ends_with(text):
    return "%" + _escape(text)


def contains(text):
    return "%" + _escape(text) + "%"
