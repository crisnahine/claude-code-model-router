import json

from alderwick.web.app import App
from alderwick.web.ratelimit import RateLimit
from tests.support import HouseCase


class RequestLog(HouseCase):
    def lines(self, *requests):
        with self.assertLogs("alderwick.requests", "INFO") as caught:
            for method, path, options in requests:
                self.call(method, path, **options)
        return [json.loads(record.getMessage()) for record in caught.records]

    def test_one_line_for_each_request(self):
        cookie = self.cookie_session()
        first, second = self.lines(
            ("GET", "/bookings", {"cookie": cookie, "user_agent": "Alderwick/8.4 (web)"}),
            ("GET", "/nowhere", {}),
        )
        self.assertEqual((first["route"], first["status"], first["member"]), ("/bookings", 200, self.sunna.id))
        self.assertEqual(first["headers"], {"cookie": "[hidden]", "user-agent": "Alderwick/8.4 (web)"})
        self.assertEqual((second["route"], second["status"], second["member"]), (None, 404, None))

    def test_a_link_is_a_pattern(self):
        line, = self.lines(("GET", "/calendar/abc.def.ics", {}))
        self.assertEqual((line["route"], line["status"]), ("/calendar/{link}.ics", 400))


class Limits(HouseCase):
    def setUp(self):
        super().setUp()
        self.app = App(self.conn, RateLimit(3))

    def test_for_each_member(self):
        cookie, other = self.cookie_session(), self.cookie_session(self.odd, value="cookie-2")
        self.assertEqual([self.call("GET", "/me", cookie=cookie)[0] for _ in range(4)], [200, 200, 200, 429])
        self.assertEqual(self.call("GET", "/me", cookie=other)[0], 200)
        self.pass_time(minutes=1)
        self.assertEqual(self.call("GET", "/me", cookie=cookie)[0], 200)

    def test_for_each_address_when_nobody_is_signed_in(self):
        self.assertEqual([self.call("GET", "/me")[0] for _ in range(4)], [401, 401, 401, 429])
        self.assertEqual(self.call("GET", "/me", address="192.0.2.8")[0], 401)


class Calendar(HouseCase):
    def test_a_link_reads_the_bookings(self):
        cookie = self.cookie_session()
        body = {"room": self.booth, "starts_at": "2026-11-04T09:00:00Z", "ends_at": "2026-11-04T09:30:00Z"}
        self.assertEqual(self.call("POST", "/bookings", body, cookie=cookie, x_csrf_token="csrf-1")[0], 201)
        _, data = self.call("GET", "/me/calendar-link", cookie=cookie)
        status, text = self.call("GET", data["url"].partition(".example")[2])
        self.assertEqual(status, 200)
        self.assertIn(b"DTSTART:20261104T090000Z\r\nDTEND:20261104T093000Z\r\nSUMMARY:Phone booth\r\n", text)
        self.assertTrue(all(len(line) <= 75 for line in text.split(b"\r\n")))
