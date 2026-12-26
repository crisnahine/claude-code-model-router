"""A clock, a database and two providers that live in memory."""
import copy
from contextlib import contextmanager

from lido import config
from lido.app import App
from lido.errors import NotFound
from lido.payments.transport import unpack
from lido.web.router import Request

START = 1_790_000_000.0


class FakeClock:
    def __init__(self, now: float = START):
        self._now = now
        self.slept = []

    def now(self) -> float:
        return self._now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self._now += seconds

    advance = sleep


class MemoryTransaction:
    def __init__(self, database):
        self._database = database
        self._undo = []

    def insert(self, table, **values):
        row_id = self._database.next_id(table)
        self._database.tables.setdefault(table, {})[row_id] = {"id": row_id, **copy.deepcopy(values)}
        self._undo.append(lambda: self._database.tables[table].pop(row_id))
        return row_id

    def update(self, table, row_id, **values):
        row = self._row(table, row_id)
        before = {name: row.get(name) for name in values}
        row.update(copy.deepcopy(values))
        self._undo.append(lambda: row.update(before))

    def get(self, table, row_id):
        return copy.deepcopy(self._row(table, row_id))

    def find(self, table, **where):
        rows = self._database.tables.get(table, {})
        return [copy.deepcopy(row) for _, row in sorted(rows.items())
                if all(row.get(name) == value for name, value in where.items())]

    def _row(self, table, row_id):
        try:
            return self._database.tables[table][row_id]
        except KeyError:
            raise NotFound(f"{table} {row_id}") from None

    def roll_back(self):
        for step in reversed(self._undo):
            step()


class MemoryDatabase:
    """Keeps to lido/db.py: each transaction is independent of the others that are open."""

    def __init__(self):
        self.tables = {}
        self._ids = {}

    def next_id(self, table):
        self._ids[table] = self._ids.get(table, 0) + 1
        return self._ids[table]

    @contextmanager
    def transaction(self):
        tx = MemoryTransaction(self)
        try:
            yield tx
        except BaseException:
            tx.roll_back()
            raise

    def rows(self, table):
        return [row for _, row in sorted(self.tables.get(table, {}).items())]


class FakeProviders:
    """Stands in for HttpTransport. Both providers say yes, unless `script` has something else for the next requests: a
    status with a body, or an exception."""

    def __init__(self, script=()):
        self.script = list(script)
        self.sent = []

    def send(self, provider, method, url, headers, body, timeouts):
        path = url.split(".example", 1)[1]
        self.sent.append((provider, method, path))
        step = self.script.pop(0) if self.script else (200, b'{"id": "m-%d", "slip": "c-%d"}' % ((len(self.sent),) * 2))
        if isinstance(step, Exception):
            raise step
        return unpack(provider, *step)


def make_app(script=(), environment="development", **changes):
    """An app with one customer (1), one membership (1) with 20 days to go and one course (1) with two places."""
    clock = FakeClock()
    app = App(config.merge(config.load(environment, {}), changes), MemoryDatabase(), clock, FakeProviders(script))
    app.sent = lambda: app.payments._first._transport.sent
    with app.db.transaction() as tx:
        tx.insert("customers", status="active", email="ada@mail.example", name="Ada Wrenfield", language="en",
                  created_at=START)
        tx.insert("memberships", status="active", customer_id=1, mandate_id="MND-77", valid_until=START + 20 * 86400)
        tx.insert("courses", status="open", title="Front crawl, evenings", places=2, price=14500)
    return app


def call(app, method, path, **body):
    return app.handle(Request(method, path, body, customer=1))
