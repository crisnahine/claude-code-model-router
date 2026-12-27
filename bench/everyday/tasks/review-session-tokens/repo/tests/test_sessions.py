from alderwick.auth import sessions
from alderwick.jobs import purge_sessions
from tests.support import HouseCase


class SigningIn(HouseCase):
    def test_gives_a_pair_that_works(self):
        pair = self.sign_in()
        self.assertEqual(pair["expires_in"], 600)
        status, me = self.call("GET", "/me", token=pair["access_token"])
        self.assertEqual((status, me["name"]), (200, "Sunna Reyk"))

    def test_the_wrong_password(self):
        wrong = self.call("POST", "/sign-in", {"email": self.sunna.email, "password": "something else"})
        unknown = self.call("POST", "/sign-in", {"email": "who@reyk.example", "password": "something else"})
        self.assertEqual(wrong, unknown)
        self.assertEqual(wrong[0], 401)

    def test_nobody_is_signed_in_without_anything(self):
        self.assertEqual(self.call("GET", "/me")[0], 401)
        self.assertEqual(self.call("GET", "/me", authorization="Basic c3VubmE6eA==")[0], 401)


class AccessTokens(HouseCase):
    def test_run_out_after_ten_minutes(self):
        token = self.sign_in()["access_token"]
        self.pass_time(minutes=9)
        self.assertEqual(self.call("GET", "/me", token=token)[0], 200)
        self.pass_time(minutes=1)
        self.assertEqual(self.call("GET", "/me", token=token)[0], 401)

    def test_a_changed_one_is_no_good(self):
        body, _, mac = self.sign_in()["access_token"].partition(".")
        other = self.sign_in(self.odd)["access_token"].partition(".")[0]
        self.assertEqual(self.call("GET", "/me", token=f"{other}.{mac}")[0], 401)
        self.assertEqual(self.call("GET", "/me", token="nonsense")[0], 401)

    def test_a_new_role_counts_at_once(self):
        token = self.sign_in()["access_token"]
        self.assertEqual(self.call("POST", "/invitations", {"email": "a@b.example", "plan": "desk"}, token=token)[0], 403)
        manager = self.sign_in(self.odd)["access_token"]
        self.call("POST", f"/members/{self.sunna.id}/role", {"role": "manager"}, token=manager)
        self.assertEqual(self.call("POST", "/invitations", {"email": "a@b.example", "plan": "desk"}, token=token)[0], 201)


class Refreshing(HouseCase):
    def refresh(self, token):
        return self.call("POST", "/session/refresh", {"refresh_token": token})

    def test_gives_the_next_pair(self):
        first = self.sign_in()
        self.pass_time(minutes=30)
        status, second = self.refresh(first["refresh_token"])
        self.assertEqual(status, 200)
        self.assertNotEqual(first["refresh_token"], second["refresh_token"])
        self.assertEqual(self.call("GET", "/me", token=second["access_token"])[0], 200)

    def test_a_token_works_once(self):
        first = self.sign_in()
        self.assertEqual(self.refresh(first["refresh_token"])[0], 200)
        self.assertEqual(self.refresh(first["refresh_token"])[0], 401)

    def test_a_token_is_good_for_fourteen_days(self):
        first, other = self.sign_in(), self.sign_in()
        self.pass_time(days=13, hours=23)
        self.assertEqual(self.refresh(first["refresh_token"])[0], 200)
        self.pass_time(hours=1)
        self.assertEqual(self.refresh(other["refresh_token"])[0], 401)

    def test_an_unknown_token(self):
        self.assertEqual(self.refresh("nonsense")[0], 401)
        self.assertEqual(self.refresh(None)[0], 400)

    def test_the_database_has_no_token(self):
        pair = self.sign_in()
        stored = [row["digest"] for row in self.conn.execute("SELECT digest FROM refresh_tokens")]
        self.assertEqual(len(stored), 1)
        self.assertNotIn(pair["refresh_token"], stored)


class SigningOut(HouseCase):
    def test_ends_the_session_of_the_token(self):
        here, there = self.sign_in(), self.sign_in()
        self.call("POST", "/sign-out", {"refresh_token": here["refresh_token"]}, token=here["access_token"])
        self.assertEqual(self.call("POST", "/session/refresh", {"refresh_token": here["refresh_token"]})[0], 401)
        self.assertEqual(self.call("POST", "/session/refresh", {"refresh_token": there["refresh_token"]})[0], 200)

    def test_everywhere(self):
        here, there, cookie = self.sign_in(), self.sign_in(), self.cookie_session()
        self.assertEqual(self.call("POST", "/sign-out-everywhere", token=here["access_token"])[0], 200)
        for pair in (here, there):
            self.assertEqual(self.call("POST", "/session/refresh", {"refresh_token": pair["refresh_token"]})[0], 401)
        self.assertEqual(self.call("GET", "/me", cookie=cookie)[0], 401)

    def test_the_list_of_sessions(self):
        self.sign_in()
        self.pass_time(days=1)
        pair = self.sign_in()
        _, data = self.call("GET", "/sessions", token=pair["access_token"])
        self.assertEqual(
            data["sessions"],
            [
                {"signed_in_at": "2026-11-04T10:15:00Z", "ends_at": "2027-01-03T10:15:00Z"},
                {"signed_in_at": "2026-11-03T10:15:00Z", "ends_at": "2027-01-02T10:15:00Z"},
            ],
        )


class Cookies(HouseCase):
    def test_go_on_working_for_thirty_days(self):
        cookie = self.cookie_session()
        self.pass_time(days=29)
        self.assertEqual(self.call("GET", "/me", cookie=cookie)[0], 200)
        self.pass_time(days=1)
        self.assertEqual(self.call("GET", "/me", cookie=cookie)[0], 401)

    def test_a_write_needs_the_csrf_token(self):
        cookie = self.cookie_session()
        self.assertEqual(self.call("POST", "/sign-out", cookie=cookie)[0], 403)
        self.assertEqual(self.call("POST", "/sign-out", cookie=cookie, x_csrf_token="csrf-1")[0], 200)
        self.assertEqual(self.call("GET", "/me", cookie=cookie)[0], 401)

    def test_the_header_goes_first(self):
        cookie = self.cookie_session()
        self.assertEqual(self.call("GET", "/me", cookie=cookie, token="nonsense")[0], 401)
        token = self.sign_in(self.odd)["access_token"]
        self.assertEqual(self.call("GET", "/me", cookie=cookie, token=token)[1]["id"], self.odd.id)

    def test_can_be_traded_for_tokens(self):
        cookie = self.cookie_session()
        self.pass_time(days=5)
        self.assertEqual(self.call("POST", "/session/exchange", cookie=cookie)[0], 403)
        status, pair = self.call("POST", "/session/exchange", cookie=cookie, x_csrf_token="csrf-1")
        self.assertEqual(status, 200)
        _, data = self.call("GET", "/sessions", token=pair["access_token"])
        self.assertEqual([session["signed_in_at"] for session in data["sessions"]], ["2026-11-03T10:15:00Z"])
        self.assertEqual(self.call("POST", "/session/exchange", token=pair["access_token"])[0], 400)


class Purging(HouseCase):
    def test_a_week_after_the_end(self):
        self.cookie_session()
        pair = self.sign_in()
        self.sign_in()
        self.call("POST", "/sign-out", {"refresh_token": pair["refresh_token"]}, token=pair["access_token"])
        self.pass_time(days=7)
        self.assertEqual(purge_sessions.run(self.conn), 0)
        self.pass_time(hours=1)
        self.assertEqual(purge_sessions.run(self.conn), 1)
        self.pass_time(days=14)
        self.assertEqual(purge_sessions.run(self.conn), 1)
        self.assertIsNotNone(sessions.find(self.conn, "cookie-1"))
        self.pass_time(days=9)
        self.assertEqual(purge_sessions.run(self.conn), 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM refresh_tokens").fetchone()[0], 0)
