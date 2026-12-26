"""Members: who they are and what they may do."""
import dataclasses

from alderwick import bookings
from alderwick.db import transaction
from alderwick.errors import BadRequest, Conflict, NotFound

ROLES = ("member", "manager")


@dataclasses.dataclass(frozen=True)
class Member:
    id: int
    name: str
    email: str
    role: str
    plan: str
    active: bool

    @property
    def is_manager(self):
        return self.role == "manager"


def _member(row):
    return Member(row["id"], row["name"], row["email"], row["role"], row["plan"], bool(row["active"]))


def add(conn, name, email, plan, password_hash, role="member"):
    """Adds a member and returns the id. The caller is inside a transaction."""
    email = email.strip().lower()
    if conn.execute("SELECT 1 FROM members WHERE email = ?", (email,)).fetchone():
        raise Conflict("somebody has an account with this address")
    done = conn.execute(
        "INSERT INTO members (name, email, role, plan, active, password_hash) VALUES (?, ?, ?, ?, 1, ?)",
        (name.strip(), email, role, plan, password_hash),
    )
    return done.lastrowid


def load(conn, member_id):
    """A member, active or not."""
    row = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if row is None:
        raise NotFound(f"no member {member_id}")
    return _member(row)


def by_email(conn, email):
    """The member with an address, active or not, or None."""
    row = conn.execute("SELECT * FROM members WHERE email = ?", (email.strip().lower(),)).fetchone()
    return _member(row) if row else None


def set_role(conn, member_id, role):
    if role not in ROLES:
        raise BadRequest(f"a role is one of {', '.join(ROLES)}")
    load(conn, member_id)
    conn.execute("UPDATE members SET role = ? WHERE id = ?", (role, member_id))


def deactivate(conn, member_id):
    """For somebody who leaves. Cancels their bookings to come. Opens a transaction."""
    with transaction(conn):
        member = load(conn, member_id)
        conn.execute("UPDATE members SET active = 0 WHERE id = ?", (member.id,))
        bookings.drop_to_come(conn, member.id)
