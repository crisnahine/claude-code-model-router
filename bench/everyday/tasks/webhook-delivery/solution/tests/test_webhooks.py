import base64
import hashlib
import hmac
import json
from pathlib import Path

from stallbook.net import Response
from stallbook.webhooks.signing import signature
from tests.helpers import SATURDAY, AppCase, FakeTransport

PAGE = Path(__file__).resolve().parent.parent / "docs/webhooks.md"
URL = "https://hooks.lanternquay.example/in"


class WebhookTest(AppCase):
    settings = {"webhook_timeout_seconds": 7, "hold_minutes": 60 * 24 * 90}

    def setUp(self):
        super().setUp()
        self.market_id, self.trader_id = self.market(), self.trader()
        self.clock.advance(seconds=1)
        self.endpoint = self.app.endpoints.create(URL, ["*"])

    def hold(self, pitch="A2"):
        return self.app.bookings.hold(self.market_id, pitch, SATURDAY, self.trader_id, "web", "Clem")["id"]

    def answer(self, *answers):
        self.transport.answers = list(answers)

    def sent(self):
        """(event, attempt, subject) of each request since the last look."""
        found = [(headers["Stallbook-Event"], headers["Stallbook-Attempt"], json.loads(body)["subject"][-1])
                 for _, headers, body, _ in self.transport.sent]
        self.transport.sent.clear()
        return found

    def deliveries(self, **query):
        return self.call("GET", f"/v1/webhook-endpoints/{self.endpoint['id']}/deliveries", **query)[1]["items"]

    def test_a_request(self):
        self.hold()
        self.app.tick()
        ((url, headers, body, timeout),) = self.transport.sent
        self.assertEqual((url, timeout), (URL, 7))
        self.assertNotIn(b'"_', body)
        self.assertIn("Zoë Brannigan".encode("utf-8"), body)
        key = base64.b64decode(self.endpoint["secret"][6:])
        seconds = int(self.clock.now().timestamp())
        signed = f"{seconds}.{headers['Stallbook-Delivery']}.".encode("ascii") + body
        self.assertEqual(headers["Stallbook-Signature"],
                         f"t={seconds},v1={hmac.new(key, signed, hashlib.sha256).hexdigest()}")

    def test_the_example_of_the_page(self):
        page = PAGE.read_text(encoding="utf-8").split("Secret `")[1]
        secret = page.split("`")[0]
        body, want = (part.strip() for part in page.split("```")[1:4:2])
        endpoint = {"secret": secret, "previous_secret": None}
        self.assertEqual(signature(endpoint, "wd_000017", body.encode("utf-8"), 1772868600, ""), want)

    def test_a_failure_holds_back_its_subject_alone(self):
        first, _ = self.hold(), self.hold("A3")
        self.app.bookings.confirm(first, "Clem")
        self.answer(500)
        self.app.tick()
        self.assertEqual(self.sent(), [("booking.held", "1", "1"), ("booking.held", "1", "2")])
        self.clock.advance(seconds=30)
        self.app.tick()
        self.assertEqual(self.sent(), [("booking.held", "2", "1"), ("booking.confirmed", "1", "1"),
                                       ("invoice.issued", "1", "1")])

    def test_six_tries_then_a_replay(self):
        self.hold()
        self.answer(*[None, 500, 429, 408, 599, 503] * 2)
        for round_ in (1, 2):
            for wait in (0, 30, 120, 600, 3600, 21600):
                self.clock.advance(seconds=wait)
                self.app.tick()
            (dead,) = self.call("GET", "/v1/dead-letters")[1]["items"]
            self.assertEqual((dead["reason"], dead["attempts"], dead["last_status"]), ("exhausted", 6 * round_, 503))
            status, again = self.call("POST", f"/v1/dead-letters/{dead['id']}/replay")
            self.assertEqual((status, again["status"], again["attempts"]), (200, "pending", 6 * round_))
        self.app.tick()
        self.assertEqual(self.deliveries()[0]["status"], "delivered")

    def test_retry_after(self):
        for text, seconds in (("90", 90), ("5", 30), ("999999", 43200), ("Mon, 02 Mar 2026 09:00:01 GMT", 3600), ("x", 30)):
            self.hold()
            self.answer(Response(429, {"retry-after": text}))
            self.app.tick()
            waiting = self.deliveries(status="pending")[0]
            self.clock.advance(seconds=seconds, milliseconds=-1)
            self.app.tick()
            self.assertEqual(self.deliveries(status="pending"), [waiting])
            self.clock.advance(milliseconds=1)
            self.app.tick()
            self.assertEqual(self.deliveries(status="pending"), [])
            self.app.bookings.cancel(self.app.bookings.find()[-1]["id"], "test", "Clem")
            self.app.tick()
            self.clock.set("2026-03-02T08:00:01.000Z")

    def test_gone(self):
        self.app.bookings.confirm(self.hold(), "Clem")
        self.answer(410)
        self.app.tick()
        self.assertEqual([item["reason"] for item in self.deliveries()], ["gone", "endpoint_gone", "endpoint_gone"])
        endpoint = self.app.endpoints.get(self.endpoint["id"])
        self.assertEqual((endpoint["enabled"], endpoint["disabled_reason"]), (False, "gone"))
        path = f"/v1/webhook-endpoints/{endpoint['id']}/replay"
        self.assertEqual(self.call("POST", path)[1]["error"]["code"], "endpoint_disabled")
        self.app.endpoints.enable(endpoint["id"])
        self.assertEqual(self.call("POST", path), (200, {"replayed": 3}))

    def test_a_dead_letter_outlives_its_event_and_its_endpoint(self):
        self.hold()
        self.answer(400)
        self.app.tick()
        body = self.transport.sent[0][2]
        self.clock.advance(days=20)
        self.app.tick()
        self.app.nightly()
        self.assertEqual(self.types(), [])
        self.transport.sent.clear()
        (dead,) = self.call("GET", "/v1/dead-letters")[1]["items"]
        self.answer(400)
        self.call("POST", f"/v1/dead-letters/{dead['id']}/replay")
        self.app.tick()
        self.assertEqual(self.transport.sent[0][2], body)
        self.app.endpoints.delete(self.endpoint["id"])
        _, data = self.call("POST", f"/v1/dead-letters/{dead['id']}/replay")
        self.assertEqual(data["error"]["code"], "endpoint_deleted")

    def test_a_stop_loses_nothing(self):
        self.hold(), self.hold("A3")

        class Broken(FakeTransport):
            def post(self, *args, **more):
                super().post(*args, **more)
                if len(self.sent) == 2:
                    raise KeyError("a bug")
                return Response(200)

        self.app.webhooks.transport = Broken()
        with self.assertRaises(KeyError):
            self.app.tick()
        self.app = self.open()
        self.app.tick()
        self.assertEqual(self.sent(), [("booking.held", "1", "2")])
