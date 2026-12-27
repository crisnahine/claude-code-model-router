from tests.support import WorldCase


class Routes(WorldCase):
    def test_an_address_that_is_not_there(self):
        self.assertRefused(self.ask("GET", "/houses"), 404, "unknown_path")
        self.assertRefused(self.send("invoices", "a,b\n1,2\n"), 404, "unknown_path")

    def test_a_method_that_the_address_does_not_take(self):
        self.assertRefused(self.ask("DELETE", "/sites/mill/tenants"), 405, "unknown_method")
        self.assertRefused(self.ask("POST", "/sites"), 405, "unknown_method")

    def test_a_slash_at_the_end(self):
        self.assertEqual(self.ask("GET", "/sites/").status, 200)

    def test_a_fault_of_ours_is_a_500(self):
        self.store.sites = None
        answer = self.ask("GET", "/sites")
        self.assertEqual((answer.status, answer.payload["error"]), (500, "internal"))


class SigningIn(WorldCase):
    def test_without_a_token(self):
        self.assertRefused(self.ask("GET", "/sites", who=None), 401, "not_signed_in")

    def test_an_unknown_token(self):
        self.assertRefused(self.ask("GET", "/sites", who="nobody"), 401, "not_signed_in")

    def test_the_last_day_of_a_token(self):
        self.now = self.now.replace(day=31)
        self.assertEqual(self.ask("GET", "/sites").status, 200)
        self.now = self.now.replace(year=2027, month=1, day=1)
        self.assertRefused(self.ask("GET", "/sites"), 401, "not_signed_in")

    def test_the_roles(self):
        self.assertRefused(self.send("readings", "meter,read_on,value\nP-101,2026-11-30,1\n", who="rhea"), 403, "not_allowed")
        self.assertRefused(self.ask("GET", "/sites/mill/bills", who="cato"), 403, "not_allowed")
        self.assertEqual(self.ask("GET", "/sites/mill/bills", who="ada").status, 200)
