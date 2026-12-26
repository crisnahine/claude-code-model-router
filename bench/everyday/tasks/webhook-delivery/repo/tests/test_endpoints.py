import base64

from stallbook.errors import BadRequest, Conflict, NotFound
from tests.helpers import AppCase

URL = "https://hooks.lanternquay.example/stallbook"


class EndpointTest(AppCase):
    def test_create(self):
        endpoint = self.app.endpoints.create(URL, ["booking.*", "invoice.paid", "booking.*"], "Visitor app")
        self.assertEqual((endpoint["id"], endpoint["enabled"], endpoint["events"]),
                         ("we_000001", True, ["booking.*", "invoice.paid"]))
        self.assertTrue(endpoint["secret"].startswith("whsec_"))
        self.assertEqual(len(base64.b64decode(endpoint["secret"][6:])), 24)

    def test_what_is_refused(self):
        for url in ("http://a.example/x", "https://", "https://me:pw@a.example/", "https://a.example/#x", 7):
            with self.assertRaises(BadRequest):
                self.app.endpoints.create(url, ["*"])
        for events in ([], "booking.held", ["booking"], ["bookings.*"], ["booking.held", 3], ["invoice.payment"]):
            with self.assertRaises(BadRequest):
                self.app.endpoints.create(URL, events)
        self.app.endpoints.create(URL, ["*", "invoice.payment.*", "trader.registered"])

    def test_change_the_secret(self):
        first = self.app.endpoints.create(URL, ["*"])
        second = self.app.endpoints.rotate_secret(first["id"])
        self.assertEqual((second["previous_secret"], second["previous_secret_expires_at"]),
                         (first["secret"], "2026-03-03T08:00:00.000Z"))
        self.assertNotEqual(second["secret"], first["secret"])

    def test_update_enable_disable_delete(self):
        endpoint_id = self.app.endpoints.create(URL, ["*"])["id"]
        changed = self.app.endpoints.update(endpoint_id, events=["market.closed"])
        self.assertEqual((changed["url"], changed["events"]), (URL, ["market.closed"]))
        self.assertEqual(self.app.endpoints.disable(endpoint_id)["disabled_reason"], "by hand")
        self.assertTrue(self.app.endpoints.enable(endpoint_id)["enabled"])
        self.app.endpoints.delete(endpoint_id)
        with self.assertRaises(NotFound):
            self.app.endpoints.get(endpoint_id)
        self.assertEqual(self.app.endpoints.create(URL, ["*"])["id"], "we_000002")

    def test_not_too_many(self):
        for number in range(20):
            self.app.endpoints.create(f"{URL}/{number}", ["*"])
        with self.assertRaises(Conflict):
            self.app.endpoints.create(URL, ["*"])

    def test_the_api_hides_the_secret(self):
        status, made = self.call("POST", "/v1/webhook-endpoints", {"url": URL, "events": ["*"]})
        self.assertEqual(status, 201)
        self.assertIn("secret", made)
        _, shown = self.call("GET", f"/v1/webhook-endpoints/{made['id']}", token="v")
        self.assertNotIn("secret", shown)
        self.assertNotIn("previous_secret", shown)
        status, changed = self.call("POST", f"/v1/webhook-endpoints/{made['id']}/rotate-secret")
        self.assertEqual((status, "secret" in changed), (200, True))
        self.assertEqual(self.call("DELETE", f"/v1/webhook-endpoints/{made['id']}")[0], 200)
        self.assertEqual(self.call("GET", f"/v1/webhook-endpoints/{made['id']}")[0], 404)
