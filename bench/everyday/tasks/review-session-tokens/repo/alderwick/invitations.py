"""Managers invite people by mail. An invitation is good for a week and for one account."""
from alderwick import accounts, allowances, clock, config, mail, members
from alderwick.auth import links, passwords
from alderwick.db import transaction
from alderwick.errors import BadRequest, Conflict, NotFound


def invite(conn, manager, email, plan):
    """Mails an invitation and returns its id. Opens a transaction."""
    email = email.strip().lower()
    if email.count("@") != 1:
        raise BadRequest(f"not a mail address: {email}")
    if plan not in allowances.PLANS:
        raise BadRequest(f"a plan is one of {', '.join(allowances.PLANS)}")
    with transaction(conn):
        if members.by_email(conn, email):
            raise Conflict("somebody has an account with this address")
        invitation = conn.execute(
            "INSERT INTO invitations (email, plan, invited_by, at) VALUES (?, ?, ?, ?)",
            (email, plan, manager.id, clock.text()),
        ).lastrowid
        link = links.make("invite", invitation, hours=24 * config.INVITE_LINK_DAYS)
        mail.send(conn, email, "Come and work with us", f"{config.PUBLIC_URL}/invitations/{link}")
    return invitation


def accept(conn, link, name, password):
    """Makes an account for whoever has the link and returns the member. Opens a transaction."""
    invitation = links.read(link, "invite")
    accounts.check_new_password(password)
    if not isinstance(name, str) or not name.strip():
        raise BadRequest("we need your name")
    hashed = passwords.hash_password(password)
    with transaction(conn):
        row = conn.execute("SELECT email, plan, accepted_at FROM invitations WHERE id = ?", (invitation,)).fetchone()
        if row is None:
            raise NotFound("no such invitation")
        if row["accepted_at"] is not None:
            raise Conflict("this invitation was used")
        member_id = members.add(conn, name, row["email"], row["plan"], hashed)
        conn.execute("UPDATE invitations SET accepted_at = ? WHERE id = ?", (clock.text(), invitation))
    return members.load(conn, member_id)
