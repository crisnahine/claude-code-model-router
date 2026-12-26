"""What the tests share: an app with a clock that stands still, a transport that is no network, and a filled market."""
import shutil
import tempfile
import unittest
from pathlib import Path

from stallbook import jsonio
from stallbook.app import App
from stallbook.clock import FixedClock
from stallbook.config import Config
from stallbook.http.messages import Request
from stallbook.net import Response, TransportError

TOKENS = {"v": ("Vera", "viewer"), "c": ("Clem", "clerk"), "m": ("Mina", "manager")}
MONDAY = "2026-03-02T08:00:00.000Z"
SATURDAY = "2026-03-07"


class FakeTransport:
    """Answers each request with the next of `answers`: a status, a Response, or None for no answer at all. When they
    have run out it answers 200. `sent` holds (url, headers, body, timeout) of every request."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.sent = []

    def post(self, url, headers, body, timeout):
        self.sent.append((url, dict(headers), body, timeout))
        answer = self.answers.pop(0) if self.answers else 200
        if answer is None:
            raise TransportError("timed out")
        return answer if isinstance(answer, Response) else Response(answer)


class AppCase(unittest.TestCase):
    """A test with an app of its own in a temporary folder."""

    settings = {}

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="stallbook-"))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.clock = FixedClock(MONDAY)
        self.transport = FakeTransport()
        self.app = self.open()

    def open(self):
        app = App(Config(database=str(self.folder / "test.db"), tokens=TOKENS, **self.settings), self.clock,
                  self.transport)
        self.addCleanup(app.close)
        return app

    def call(self, method, path, body=None, token="m", **query):
        """(status, data) of one request to the API."""
        data = b"" if body is None else jsonio.readable(body)
        answer = self.app.handle(Request(method, path, query, {"Authorization": f"Bearer {token}"}, data))
        return answer.status, answer.data

    def market(self, name="Vättern Square", weekday=5):
        pitches = [{"code": "A1", "metres": 3, "corner": True}, {"code": "A2", "metres": 3},
                   {"code": "A3", "metres": 4, "power": True}, {"code": "B1", "metres": 6, "power": True}]
        return self.app.markets.create(name, "Skelwick", weekday, "08:00", "15:00", pitches)["id"]

    def trader(self, name="Zoë Brannigan", trade="food", email="zoe@brannigan.example"):
        return self.app.traders.register(name, trade, email, "Clem")["id"]

    def types(self):
        return [event.type for event in self.app.events.after(0)]
