"""Stand-ins for the database and the clock."""
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orders.clock import Clock  # noqa: E402


class FixedClock(Clock):
    def __init__(self, moment: datetime = datetime(2027, 1, 14, 9, 30, tzinfo=timezone.utc)) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


class FakeCursor:
    """Remembers what was sent to it, and answers with the rows that the test gave it, one list for each statement that
    asks for rows."""

    def __init__(self, *answers) -> None:
        self.sent = []
        self.answers = list(answers)
        self.rows = []

    def execute(self, sql, params=None) -> None:
        self.sent.append((" ".join(sql.split()), params))
        if sql.lstrip().upper().startswith("SELECT") or "RETURNING" in sql:
            self.rows = list(self.answers.pop(0)) if self.answers else []

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return list(self.rows)

    def statements(self, start: str):
        return [(sql, params) for sql, params in self.sent if sql.startswith(start)]


class FakeDatabase:
    def __init__(self, cursor: FakeCursor) -> None:
        self.cursor = cursor

    @contextmanager
    def transaction(self):
        yield self.cursor
