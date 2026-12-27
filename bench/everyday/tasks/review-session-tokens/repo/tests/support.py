"""A house in memory for the tests: two rooms, a member and a manager."""
import datetime as dt
import json
import unittest

from alderwick import config

config.PASSWORD_ROUNDS = 500  # before anything is hashed
config.SIGNING_KEY = "a key for the tests"

from alderwick import clock, db, members, rooms  # noqa: E402
from alderwick.auth import passwords, sessions  # noqa: E402
from alderwick.web.app import App  # noqa: E402
from alderwick.web.http import Request  # noqa: E402

TUESDAY = dt.datetime(2026, 11, 3, 10, 15, tzinfo=dt.timezone.utc)
PASSWORD = "correct horse battery"


class HouseCase(unittest.TestCase):
    def setUp(self):
        clock.stop_at(TUESDAY)
        self.addCleanup(clock.stop_at, None)
        self.conn = db.open_database(":memory:")
        self.addCleanup(self.conn.close)
        db.migrate(self.conn)
        hashed = passwords.hash_password(PASSWORD)
        self.sunna = members.load(self.conn, members.add(self.conn, "Sunna Reyk", "sunna@reyk.example", "desk", hashed))
        self.odd = members.load(
            self.conn, members.add(self.conn, "Odd Hamre", "odd@alderwick.example", "office", hashed, role="manager")
        )
        self.booth = rooms.add(self.conn, "Harbour", "Phone booth", 1, 1)
        self.board = rooms.add(self.conn, "Harbour", "Board room", 14, 6)
        self.app = App(self.conn)

    def pass_time(self, **delta):
        clock.stop_at(clock.now() + dt.timedelta(**delta))

    def call(self, method, path, body=None, token=None, cookie=None, address="192.0.2.7", **headers):
        """Sends a request and returns the status and the data of the answer."""
        headers = {name.replace("_", "-"): value for name, value in headers.items()}
        cookies = {}
        if token:
            headers["authorization"] = f"Bearer {token}"
        if cookie:
            cookies = {sessions.COOKIE: cookie}
            headers["cookie"] = f"{sessions.COOKIE}={cookie}"
        body = b"" if body is None else json.dumps(body).encode()
        response = self.app.handle(Request(method, path, address, headers, cookies, body))
        data = response.encoded()
        return response.status, json.loads(data) if response.content_type == "application/json" else data

    def sign_in(self, member=None):
        """The answer to a sign-in."""
        status, data = self.call("POST", "/sign-in", {"email": (member or self.sunna).email, "password": PASSWORD})
        self.assertEqual(status, 200)
        return data

    def cookie_session(self, member=None, csrf="csrf-1", value="cookie-1"):
        """A cookie session that began now. Returns the value of the cookie."""
        self.conn.execute(
            "INSERT INTO cookie_sessions (digest, member_id, csrf, signed_in_at) VALUES (?, ?, ?, ?)",
            (sessions._digest(value), (member or self.sunna).id, csrf, clock.text()),
        )
        return value
