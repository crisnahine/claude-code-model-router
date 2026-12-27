"""Orders, memberships, courses and gift cards, as a client sees them."""
import unittest

from lido.clock import add_months
from lido.errors import ConnectTimeout
from lido.jobs import night
from tests.fakes import START, call, make_app


LINES = [{"ticket": "adult", "quantity": 2, "day": "2026-10-03"}, {"ticket": "sauna", "quantity": 1, "day": "2026-10-03"}]


class Orders(unittest.TestCase):
    def test_an_order_adds_up(self):
        answer = call(make_app(), "POST", "/v1/orders", lines=LINES)
        self.assertEqual((201, "order.created"), (answer.status, answer.key))
        self.assertEqual((3100, "€31.00"), (answer.data["total"], answer.data["total_text"]))

    def test_an_order_needs_known_tickets(self):
        answer = call(make_app(), "POST", "/v1/orders", lines=[{"ticket": "dog", "quantity": 1, "day": "2026-10-03"}])
        self.assertEqual((422, "error.invalid"), (answer.status, answer.key))

    def test_paying_issues_a_ticket_for_each_person(self):
        app = make_app()
        call(app, "POST", "/v1/orders", lines=LINES)
        answer = call(app, "POST", "/v1/orders/1/pay", card_token="tok")
        self.assertEqual((200, "order.paid", "paid"), (answer.status, answer.key, answer.data["status"]))
        self.assertEqual(["adult", "adult", "sauna"], [row["kind"] for row in app.db.rows("tickets")])
        self.assertEqual(["order_receipt"], [row["template"] for row in app.db.rows("mails")])

    def test_a_declined_card_leaves_the_order_open(self):
        app = make_app([(402, b'{"code": "no_funds"}')])
        call(app, "POST", "/v1/orders", lines=LINES)
        answer = call(app, "POST", "/v1/orders/1/pay", card_token="tok")
        self.assertEqual((402, "payment.declined"), (answer.status, answer.key))
        self.assertEqual(["open"], [row["status"] for row in app.db.rows("orders")])
        self.assertEqual([], app.db.rows("tickets"))

    def test_an_order_is_paid_once(self):
        app = make_app()
        call(app, "POST", "/v1/orders", lines=LINES)
        call(app, "POST", "/v1/orders/1/pay", card_token="tok")
        self.assertEqual(409, call(app, "POST", "/v1/orders/1/pay", card_token="tok").status)
        self.assertEqual(1, len(app.sent()))

    def test_the_second_provider_helps_when_the_first_has_no_line(self):
        app = make_app([ConnectTimeout("monteveil")] * 4)
        call(app, "POST", "/v1/orders", lines=LINES)
        answer = call(app, "POST", "/v1/orders/1/pay", card_token="tok")
        self.assertEqual(200, answer.status)
        self.assertEqual("cardanell", app.sent()[-1][0])


class Memberships(unittest.TestCase):
    def test_a_renewal_starts_where_the_old_one_ends(self):
        app = make_app()
        answer = call(app, "POST", "/v1/memberships/1/renew", months=6)
        self.assertEqual((200, "membership.renewed"), (answer.status, answer.key))
        self.assertEqual(add_months(START + 20 * 86400, 6), answer.data["valid_until"])

    def test_the_bank_can_say_no(self):
        app = make_app([(402, b'{"code": "mandate_revoked"}')])
        answer = call(app, "POST", "/v1/memberships/1/renew", months=1)
        self.assertEqual((402, "payment.declined"), (answer.status, answer.key))
        self.assertEqual(["refused"], [row["status"] for row in app.db.rows("renewals")])

    def test_months_that_we_do_not_sell(self):
        self.assertEqual(422, call(make_app(), "POST", "/v1/memberships/1/renew", months=5).status)

    def test_a_cancelled_membership_lapses_without_a_mail(self):
        app = make_app()
        call(app, "POST", "/v1/memberships/1/cancel")
        app.clock.advance(21 * 86400)
        self.assertEqual(1, night.lapse_memberships(app))
        self.assertEqual([], app.db.rows("mails"))


class Courses(unittest.TestCase):
    def test_the_last_place_fills_the_course(self):
        app = make_app()
        for swimmer in ("Bo", "Cai"):
            self.assertEqual(201, call(app, "POST", "/v1/courses/1/enrolments", swimmer=swimmer, card_token="tok").status)
        answer = call(app, "POST", "/v1/courses/1/enrolments", swimmer="Dee", card_token="tok")
        self.assertEqual((409, "course.full"), (answer.status, answer.key))
        self.assertEqual(1, call(app, "POST", "/v1/courses/1/waiting-list", swimmer="Dee").data["position"])

    def test_a_declined_card_frees_the_place(self):
        app = make_app([(402, b'{"code": "no_funds"}')])
        call(app, "POST", "/v1/courses/1/enrolments", swimmer="Bo", card_token="tok")
        self.assertEqual(2, call(app, "GET", "/v1/courses").data["courses"][0]["free"])


class GiftCards(unittest.TestCase):
    BODY = {"amount": 5000, "card_token": "tok", "recipient": "bo@mail.example", "greeting": "Happy birthday"}

    def test_a_card_goes_out_at_once(self):
        app = make_app()
        answer = call(app, "POST", "/v1/gift-cards", **self.BODY)
        self.assertEqual((201, "gift_card.sent"), (answer.status, answer.key))
        self.assertEqual(["gift_card", "gift_card_receipt"], [row["template"] for row in app.db.rows("mails")])
        self.assertRegex(app.db.rows("gift_cards")[0]["code"], r"^\w{4}-\w{4}-\w{4}$")

    def test_a_declined_card_leaves_no_gift_card(self):
        app = make_app([(402, b'{"code": "no_funds"}')])
        self.assertEqual(402, call(app, "POST", "/v1/gift-cards", **self.BODY).status)
        self.assertEqual([], app.db.rows("gift_cards"))

    def test_an_amount_has_limits(self):
        self.assertEqual(422, call(make_app(), "POST", "/v1/gift-cards", **{**self.BODY, "amount": 999}).status)


class Texts(unittest.TestCase):
    def test_both_languages_have_every_text(self):
        texts = make_app().texts
        self.assertEqual(sorted(texts["en"]), sorted(texts["nl"]))


if __name__ == "__main__":
    unittest.main()
