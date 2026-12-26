"""Signing in, passwords, roles and API keys."""
import datetime as dt
import logging
from pathlib import Path

from kit import clock as clocks
from kit.audit import Audit
from kit.caller import Caller
from kit.db import connect, new_id
from kit.errors import Invalid, NotFound, Refused
from kit.secret import digest, matches, new_token

log = logging.getLogger("identity")

SCHEMA = Path(__file__).with_name("schema.sql")
SESSION = dt.timedelta(hours=10)
FAILURES = 5
LOCK = dt.timedelta(minutes=15)
SHORTEST = 12
WRONG = "The e-mail address or the password is wrong."

ROLES = {
    "tenant": set(),
    "contractor": set(),
    "agent": {"tenants.view", "tenants.edit", "repairs.manage", "documents.manage"},
    "finance": {"tenants.view", "payments.view", "payments.bank_details", "payments.refund"},
    "manager": {"tenants.view", "tenants.edit", "tenants.sensitive", "tenants.merge", "tenants.export", "tenants.erase",
                "payments.view", "payments.refund", "payments.refund_large", "repairs.manage", "documents.manage"},
    "admin": {"users.manage", "keys.manage", "tenants.view"},
}


class Identity:
    def __init__(self, db, trail, clock=clocks.now, tokens=new_token):
        self.db = db
        self.trail = trail
        self.audit = Audit("identity", trail, clock)
        self.clock = clock
        self.tokens = tokens

    def add_user(self, user_id, kind, email, name, password, role):
        """For the import from the old system and for tests. Nothing behind the gateway calls it."""
        salt = self.tokens()
        with self.db:
            self.db.execute(
                "INSERT INTO users (id, kind, email, name, salt, password, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, kind, email.strip().lower(), name, salt, digest(password, salt), role))

    @staticmethod
    def _ref(user):
        return f"{user['kind']}:{user['id']}"

    def _user(self, user_id):
        user = self.db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if user is None:
            raise NotFound("There is no such user.")
        return user

    # Sessions

    def sign_in(self, email, password, request_id):
        """A token for a new session. From outside, every refusal looks the same."""
        now = self.clock()
        user = self.db.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
        if user is None:
            self._refuse_session(None, "unknown_user", request_id)
        if user["status"] == "disabled":
            self._refuse_session(user, "disabled", request_id)
        if user["locked_until"] and now < clocks.read(user["locked_until"]):
            self._refuse_session(user, "locked", request_id)
        if not matches(password, user["salt"], user["password"]):
            self._refuse_password(user, now, request_id)
        token = self.tokens()
        with self.db:
            self.db.execute("UPDATE users SET failures = 0, locked_until = NULL WHERE id = ?", (user["id"],))
            self.db.execute("INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
                            (token, user["id"], clocks.stamp(now + SESSION)))
            self.audit.write("session.start", "done", self._ref(user), request_id, actor=self._ref(user))
        return token

    def _refuse_session(self, user, reason, request_id):
        target = None if user is None else self._ref(user)
        self.audit.write("session.start", "refused", target, request_id, reason=reason)
        raise Refused(WRONG)

    def _refuse_password(self, user, now, request_id):
        """The fifth wrong password in a row locks the account for a while."""
        failures, locked_until = user["failures"] + 1, None
        if failures >= FAILURES:
            failures, locked_until = 0, clocks.stamp(now + LOCK)
            log.warning("locked an account after %d failures", FAILURES)
        with self.db:
            self.db.execute("UPDATE users SET failures = ?, locked_until = ? WHERE id = ?",
                            (failures, locked_until, user["id"]))
            self.audit.write("session.start", "refused", self._ref(user), request_id, reason="wrong_password")
            if locked_until:
                self.audit.write("user.lock", "done", self._ref(user), request_id, actor="service:identity")
        raise Refused(WRONG)

    def who_is(self, token, request_id):
        """The Caller behind a session's token, or None. The gateway asks for every request."""
        row = self.db.execute("SELECT users.*, sessions.expires_at FROM sessions JOIN users ON users.id = user_id "
                              "WHERE token = ?", (token,)).fetchone()
        if row is None or self.clock() >= clocks.read(row["expires_at"]):
            return None
        return Caller(row["kind"], row["id"], request_id, frozenset(ROLES[row["role"]]))

    def sign_out(self, token, request_id):
        """Ends the session. Whether there was one stays between us and the caller."""
        user = self.db.execute("SELECT users.* FROM sessions JOIN users ON users.id = user_id WHERE token = ?",
                               (token,)).fetchone()
        if user is None:
            return
        with self.db:
            self.db.execute("DELETE FROM sessions WHERE token = ?", (token,))
            self.audit.write("session.end", "done", self._ref(user), request_id, actor=self._ref(user))

    def _end_sessions(self, user_id):
        """How many there were. Call it inside the transaction that it belongs to."""
        return self.db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,)).rowcount

    # Users

    def change_password(self, caller, old, new):
        """Changes the password of the person whose pages are open, and signs them out everywhere."""
        user = self._user(caller.tenant_id or caller.id)
        if len(new) < SHORTEST:
            raise Invalid(f"A password has at least {SHORTEST} characters.")
        if caller.acting_for is not None:
            self.audit.refused(caller, "user.password", self._ref(user), "acting_for")
            raise Refused("Only the tenant can change the password.")
        if not matches(old, user["salt"], user["password"]):
            self.audit.refused(caller, "user.password", self._ref(user), "wrong_password")
            raise Refused("The old password is wrong.")
        salt = self.tokens()
        with self.db:
            self.db.execute("UPDATE users SET salt = ?, password = ? WHERE id = ?",
                            (salt, digest(new, salt), user["id"]))
            ended = self._end_sessions(user["id"])
            self.audit.done(caller, "user.password", self._ref(user), sessions_ended=ended)

    def users(self, caller):
        """Everyone with an account: a list of dicts."""
        if not caller.may("users.manage"):
            self.audit.refused(caller, "user.list", None)
            raise Refused("You can't see the users.")
        rows = self.db.execute("SELECT id, kind, email, name, role, status FROM users ORDER BY id")
        return [dict(row) for row in rows]

    def set_role(self, caller, user_id, role):
        user = self._user(user_id)
        if role not in ROLES:
            raise Invalid(f"No role is called {role}.")
        self._check_manager(caller, user, "user.role")
        if user["role"] == role:
            return
        with self.db:
            self.db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
            self.audit.done(caller, "user.role", self._ref(user), **{"from": user["role"], "to": role})
        log.info("%s has another role", user_id)

    def disable(self, caller, user_id, note=""):
        """Closes an account and ends its sessions. The note is for the next person who looks at it."""
        user = self._user(user_id)
        self._check_manager(caller, user, "user.disable")
        if user["status"] == "disabled":
            return
        with self.db:
            ended = self._end_sessions(user_id)
            self.db.execute("UPDATE users SET status = 'disabled', note = ? WHERE id = ?", (note, user_id))
            self.audit.done(caller, "user.disable", self._ref(user), sessions_ended=ended)

    def enable(self, caller, user_id):
        user = self._user(user_id)
        self._check_manager(caller, user, "user.enable")
        if user["status"] == "active":
            return
        with self.db:
            self.db.execute("UPDATE users SET status = 'active', note = NULL, failures = 0, locked_until = NULL "
                            "WHERE id = ?", (user_id,))
            self.audit.done(caller, "user.enable", self._ref(user))

    def _check_manager(self, caller, user, action):
        if not caller.may("users.manage"):
            self.audit.refused(caller, action, self._ref(user))
            raise Refused("You can't change users.")
        if user["id"] == caller.id:
            self.audit.refused(caller, action, self._ref(user), "own_account")
            raise Refused(f"{user['name']}, someone else has to change your account.")

    # API keys

    def create_api_key(self, caller, label):
        """(id, secret) of a new key. We keep a digest alone, so this is the only time that anyone sees the secret."""
        if not label.strip():
            raise Invalid("A key needs a label.")
        if not caller.may("keys.manage"):
            self.audit.refused(caller, "api_key.create", None)
            raise Refused("You can't make API keys.")
        secret, salt = self.tokens(), self.tokens()
        with self.db:
            key_id = new_id(self.db, "K")
            self.db.execute("INSERT INTO api_keys (id, owner_id, label, salt, secret) VALUES (?, ?, ?, ?, ?)",
                            (key_id, caller.id, label.strip(), salt, digest(secret, salt)))
            self.audit.done(caller, "api_key.create", f"api_key:{key_id}")
        return key_id, secret

    def revoke_api_key(self, caller, key_id):
        key = self.db.execute("SELECT * FROM api_keys WHERE id = ?", (key_id,)).fetchone()
        if key is None:
            raise NotFound("There is no such key.")
        if key["owner_id"] != caller.id and not caller.may("keys.manage"):
            self.audit.refused(caller, "api_key.revoke", f"api_key:{key_id}")
            raise Refused("This key belongs to someone else.")
        if key["revoked_at"]:
            return
        with self.db:
            self.db.execute("UPDATE api_keys SET revoked_at = ? WHERE id = ?", (clocks.stamp(self.clock()), key_id))
            self.audit.done(caller, "api_key.revoke", f"api_key:{key_id}")


def create(path, trail, **parts):
    return Identity(connect(path, SCHEMA), trail, **parts)
