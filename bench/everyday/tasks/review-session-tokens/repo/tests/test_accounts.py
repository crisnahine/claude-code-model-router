from alderwick import mail
from tests.support import PASSWORD, HouseCase

NEW = "a new and longer one"


class Passwords(HouseCase):
    def link_for(self, address):
        self.call("POST", "/password-reset", {"email": address})
        waiting = mail.outbox(self.conn, address)
        return waiting[-1][1].rpartition("/")[2] if waiting else None

    def test_change(self):
        token = self.sign_in()["access_token"]
        self.assertEqual(self.call("POST", "/me/password", {"old": "wrong", "new": NEW}, token=token)[0], 403)
        self.assertEqual(self.call("POST", "/me/password", {"old": PASSWORD, "new": "short"}, token=token)[0], 400)
        self.assertEqual(self.call("POST", "/me/password", {"old": PASSWORD, "new": NEW}, token=token)[0], 200)
        self.assertEqual(self.call("POST", "/sign-in", {"email": self.sunna.email, "password": PASSWORD})[0], 401)
        self.assertEqual(self.call("POST", "/sign-in", {"email": self.sunna.email, "password": NEW})[0], 200)

    def test_a_change_ends_the_cookies(self):
        cookie = self.cookie_session()
        body = {"old": PASSWORD, "new": NEW}
        self.assertEqual(self.call("POST", "/me/password", body, cookie=cookie, x_csrf_token="csrf-1")[0], 200)
        self.assertEqual(self.call("GET", "/me", cookie=cookie)[0], 401)

    def test_reset_with_a_link(self):
        link = self.link_for(self.sunna.email)
        self.assertEqual(self.call("POST", f"/password-reset/{link}", {"new": NEW})[0], 200)
        self.assertEqual(self.call("POST", "/sign-in", {"email": self.sunna.email, "password": NEW})[0], 200)

    def test_a_link_runs_out(self):
        link = self.link_for(self.sunna.email)
        self.pass_time(hours=2)
        self.assertEqual(self.call("POST", f"/password-reset/{link}", {"new": NEW})[0], 400)

    def test_an_unknown_address_gets_no_mail(self):
        self.assertIsNone(self.link_for("who@reyk.example"))


class Managers(HouseCase):
    def test_invite_and_accept(self):
        token = self.sign_in(self.odd)["access_token"]
        status, _ = self.call("POST", "/invitations", {"email": "Kari@Vik.example", "plan": "guest"}, token=token)
        self.assertEqual(status, 201)
        link = mail.outbox(self.conn, "kari@vik.example")[0][1].rpartition("/")[2]
        body = {"name": "Kari Vik", "password": NEW}
        self.assertEqual(self.call("POST", f"/invitations/{link}", body)[0], 201)
        self.assertEqual(self.call("POST", f"/invitations/{link}", body)[0], 409)
        self.assertEqual(self.call("POST", "/sign-in", {"email": "kari@vik.example", "password": NEW})[0], 200)

    def test_deactivate(self):
        cookie = self.cookie_session()
        manager = self.sign_in(self.odd)["access_token"]
        self.assertEqual(self.call("POST", f"/members/{self.sunna.id}/deactivate", token=manager)[0], 200)
        self.assertEqual(self.call("GET", "/me", cookie=cookie)[0], 401)
        self.assertEqual(self.call("POST", "/sign-in", {"email": self.sunna.email, "password": PASSWORD})[0], 401)

    def test_not_by_members(self):
        token = self.sign_in()["access_token"]
        self.assertEqual(self.call("POST", f"/members/{self.odd.id}/deactivate", token=token)[0], 403)
