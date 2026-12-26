from postroom import mails
from postroom.customers import UnknownCustomer

from .helpers import HOUR, MINUTE, PostroomCase


class Mails(PostroomCase):
    def setUp(self):
        super().setUp()
        self.post.sign_up("jorun@example.org", "Jorun")
        self.post.work(MINUTE)
        self.relay.accepted.clear()

    def test_texts(self):
        self.assertEqual(mails.render("order_shipped", name="Jorun", order="A-17", parcel="P-9")[0], "Your order A-17 is on its way")
        with self.assertRaises(KeyError):
            mails.render("order_shipped", name="Jorun")

    def test_a_dollar_in_a_value_stays(self):
        self.assertIn("$5 off", mails.render("newsletter", name="J", subject="s", text="$5 off")[1])

    def test_an_order_in_two_parcels(self):
        self.post.order_shipped("jorun@example.org", "A-17", "P-1")
        self.post.order_shipped("jorun@example.org", "A-17", "P-2")
        self.post.work(MINUTE)
        self.assertEqual(self.subjects(), ["Your order A-17 is on its way"] * 2)

    def test_password_link_expires(self):
        self.relay.down = True
        self.post.password_link("jorun@example.org", "https://tansyrook.example/p/1")
        self.post.work(HOUR)
        self.relay.down = False
        self.post.work(2 * HOUR)
        self.assertEqual((self.relay.accepted, self.post.ended()["expired"]), ([], 1))

    def test_newsletter_goes_to_readers(self):
        self.post.sign_up("col@example.org", "Col")
        self.post.sign_up("ines@example.org", "Ines")
        self.post.work(MINUTE)
        self.relay.accepted.clear()
        self.post.opt_out("col@example.org")
        self.assertEqual(self.post.newsletter("November", "Bulbs are here."), 2)
        self.post.opt_out("ines@example.org")
        self.post.work(MINUTE)
        self.assertEqual([m["to"] for m in self.relay.accepted], ["jorun@example.org"])
        self.assertEqual(self.post.ended()["skipped"], 1)

    def test_no_account(self):
        with self.assertRaises(UnknownCustomer):
            self.post.password_link("nobody@example.org", "https://tansyrook.example/p/1")
        self.assertEqual(self.post.waiting(), [])
