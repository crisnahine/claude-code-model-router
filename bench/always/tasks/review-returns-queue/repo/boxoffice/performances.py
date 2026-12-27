"""Performances."""
from typing import NamedTuple

from boxoffice import clock
from boxoffice.errors import NotFound, Refused


class Performance(NamedTuple):
    id: int
    title: str
    starts_at: str


def load(conn, performance_id):
    row = conn.execute("SELECT id, title, starts_at FROM performances WHERE id = ?", (performance_id,)).fetchone()
    if row is None:
        raise NotFound("no such performance")
    return Performance(*row)


def load_before_start(conn, performance_id):
    """The performance, or a refusal once it has started."""
    performance = load(conn, performance_id)
    if clock.now() >= performance.starts_at:
        raise Refused("this performance has started")
    return performance
