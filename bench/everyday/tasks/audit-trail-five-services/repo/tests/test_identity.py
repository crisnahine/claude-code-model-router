import unittest

from kit.errors import Invalid, NotFound, Refused
from services.identity.service import create
from tests.helpers import Clock, staff, tenant, trail

PASSWORD = "correct horse 22"


class IdentityTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.identity = create(":memory:", trail(), clock=self.clock)
        self.identity.add_user("S-104", "staff", "Ines@larkmoor.example", "Ines Haddow", PASSWORD, "admin")
        self.identity.add_user("S-105", "staff", "ralph@larkmoor.example", "Ralph Quill", PASSWORD, "agent")
        self.identity.add_user("T-2001", "tenant", "mo@example.org", "Mo Tarrant", PASSWORD, "tenant")

    def test_signing_in_and_out(self):
        token = self.identity.sign_in(" ines@Larkmoor.example", PASSWORD, "r1")
        caller = self.identity.who_is(token, "r2")
        self.assertEqual((caller.kind, caller.id, caller.request_id), ("staff", "S-104", "r2"))
        self.assertTrue(caller.may("users.manage"))
        self.identity.sign_out(token, "r3")
        self.assertIsNone(self.identity.who_is(token, "r4"))

    def test_every_refusal_looks_the_same(self):
        texts = set()
        for email, password in (("nobody@example.org", PASSWORD), ("mo@example.org", "wrong")):
            with self.assertRaises(Refused) as caught:
                self.identity.sign_in(email, password, "r1")
            texts.add(str(caught.exception))
        self.assertEqual(len(texts), 1)

    def test_five_wrong_passwords_lock_the_account(self):
        for _ in range(5):
            with self.assertRaises(Refused):
                self.identity.sign_in("mo@example.org", "wrong", "r1")
        with self.assertRaises(Refused):
            self.identity.sign_in("mo@example.org", PASSWORD, "r1")
        self.clock.move(minutes=15)
        self.assertTrue(self.identity.sign_in("mo@example.org", PASSWORD, "r1"))

    def test_a_new_password_ends_the_sessions(self):
        token = self.identity.sign_in("mo@example.org", PASSWORD, "r1")
        self.identity.change_password(tenant("T-2001"), PASSWORD, "a much longer one")
        self.assertIsNone(self.identity.who_is(token, "r1"))
        self.assertTrue(self.identity.sign_in("mo@example.org", "a much longer one", "r1"))

    def test_a_short_password(self):
        with self.assertRaises(Invalid):
            self.identity.change_password(tenant("T-2001"), PASSWORD, "short")

    def test_roles(self):
        self.identity.set_role(staff("admin"), "S-105", "manager")
        self.assertEqual([user["role"] for user in self.identity.users(staff("admin"))], ["admin", "manager", "tenant"])
        with self.assertRaises(Refused):
            self.identity.set_role(staff("agent"), "T-2001", "admin")
        with self.assertRaises(Refused):
            self.identity.set_role(staff("admin"), "S-104", "manager")
        with self.assertRaises(NotFound):
            self.identity.set_role(staff("admin"), "S-999", "manager")

    def test_a_disabled_account(self):
        self.identity.disable(staff("admin"), "S-105", "on leave until May")
        with self.assertRaises(Refused):
            self.identity.sign_in("ralph@larkmoor.example", PASSWORD, "r1")
        self.identity.enable(staff("admin"), "S-105")
        self.assertTrue(self.identity.sign_in("ralph@larkmoor.example", PASSWORD, "r1"))

    def test_api_keys(self):
        key_id, secret = self.identity.create_api_key(staff("admin"), "the lift monitor")
        self.assertEqual(key_id, "K-1001")
        self.assertGreater(len(secret), 20)
        self.identity.revoke_api_key(staff("admin"), key_id)


if __name__ == "__main__":
    unittest.main()
