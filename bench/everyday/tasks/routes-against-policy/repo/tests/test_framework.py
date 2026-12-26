"""Routing, rules and settings, on small examples of their own."""
import unittest

from hire.access import Rule, apply_overrides, enforce, parse, permission, requires, rules_for
from hire.callers import ANONYMOUS, Caller
from hire.http import Forbidden, MethodNotAllowed, NotFound, Request, Response, Unauthorized
from hire.routing import Group, Router
from hire.settings import load
from tests.client import CORMAC, FREYA, TILDA, Client


def sample():
    group = Group("/v1/parrots", default=permission("parrots.read"))

    @group.get("/{parrot_id}")
    def show(request, parrot_id):
        return Response({"id": parrot_id})

    @group.delete("/{parrot_id}")
    @requires("parrots.write")
    def remove(request, parrot_id):
        return Response(status=204)

    return Router([group])


class Routing(unittest.TestCase):
    def test_find(self):
        route, params = sample().find("GET", "/v1/parrots/polly")
        self.assertEqual((route.key, params), ("GET /v1/parrots/{parrot_id}", {"parrot_id": "polly"}))
        with self.assertRaises(MethodNotAllowed):
            sample().find("PUT", "/v1/parrots/polly")
        with self.assertRaises(NotFound):
            sample().find("GET", "/v1/parrots/polly/cage")

    def test_no_trailing_slash_needed(self):
        self.assertEqual(Request("get", "/v1/depots/").path, "/v1/depots")


class Rules(unittest.TestCase):
    def test_order(self):
        router = sample()
        show, remove = router.routes
        self.assertEqual(rules_for(show)[0].names, ("parrots.read",))
        self.assertEqual(rules_for(remove)[0].names, ("parrots.write",))
        apply_overrides(router.routes, {"DELETE /v1/parrots/{parrot_id}": ["parrots.release"]})
        self.assertEqual(rules_for(remove)[0].names, ("parrots.release",))

    def test_enforce(self):
        show = sample().routes[0]
        with self.assertRaises(Unauthorized):
            enforce(show, ANONYMOUS)
        with self.assertRaises(Forbidden):
            enforce(show, Caller("support"))
        enforce(show, Caller("admin"))

    def test_role_rule(self):
        self.assertFalse(Rule("role", ("finance",)).allows(Caller("admin")))

    def test_parse(self):
        self.assertEqual(parse("signed-in").kind, "signed-in")
        for bad in ("nobody", [], [1], None):
            with self.assertRaises(ValueError):
                parse(bad)


class WholeApp(unittest.TestCase):
    def test_every_environment_starts(self):
        for name in ("development", "staging", "production"):
            self.assertEqual(Client(name).call("GET", "/health").body, {"status": "ok"})
        with self.assertRaises(ValueError):
            load("moon")

    def test_sign_in_and_out(self):
        client = Client()
        self.assertEqual(client.call("POST", "/v1/auth/login", {"email": TILDA, "password": "wrong"}).status, 401)
        self.assertEqual(client.call("GET", "/v1/auth/me", email=TILDA).body["customer_id"], "c-1")
        self.assertEqual(client.call("POST", "/v1/auth/logout", email=TILDA).status, 204)
        self.assertEqual(client.call("GET", "/v1/auth/me", email=TILDA).status, 401)

    def test_api_key(self):
        client = Client()
        secret = client.call("POST", "/v1/keys", {"name": "till at Quay Street"}, FREYA).body["secret"]
        sold = {"sold": [{"depot_id": "d-1", "sku": "GLOVES-L", "count": 3}]}
        answer = client.call("POST", "/v1/stock/sync", sold, headers={"Authorization": f"Key {secret}"})
        self.assertEqual(answer.body, {"booked": 1, "unknown": []})
        self.assertEqual(client.app.store.stock.get("st-1")["count"], 137)

    def test_paying_an_invoice(self):
        client = Client()
        started = client.call("POST", "/v1/payments", {"invoice_id": "inv-1", "amount": "41.96"}, TILDA)
        self.assertEqual(started.status, 202)
        self.assertEqual(client.call("GET", "/v1/invoices/inv-1", email=CORMAC).body["status"], "part paid")
        too_much = client.call("POST", "/v1/payments", {"invoice_id": "inv-1", "amount": "42.00"}, TILDA)
        self.assertEqual(too_much.status, 409)


if __name__ == "__main__":
    unittest.main()
