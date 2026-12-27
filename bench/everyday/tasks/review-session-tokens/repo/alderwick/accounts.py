"""Passwords and how members get back in without one."""
from alderwick import config, mail, members
from alderwick.auth import links, passwords, sessions
from alderwick.db import transaction
from alderwick.errors import BadRequest, Forbidden, Unauthorized


def check_new_password(password):
    if not isinstance(password, str) or len(password) < config.PASSWORD_MIN_LENGTH:
        raise BadRequest(f"a password has at least {config.PASSWORD_MIN_LENGTH} characters")


def _hash_of(conn, member_id):
    return conn.execute("SELECT password_hash FROM members WHERE id = ?", (member_id,)).fetchone()["password_hash"]


def sign_in(conn, email, password):
    """The active member with this address and password. Anything else gets one and the same answer."""
    member = members.by_email(conn, email)
    known = passwords.matches(password, _hash_of(conn, member.id) if member else passwords.NOBODY)
    if member is None or not known or not member.active:
        raise Unauthorized("wrong address or password")
    return member


def _set_password(conn, member_id, password):
    check_new_password(password)
    hashed = passwords.hash_password(password)
    with transaction(conn):
        conn.execute("UPDATE members SET password_hash = ? WHERE id = ?", (hashed, member_id))
        sessions.end_all(conn, member_id)


def change_password(conn, member, old, new):
    """Sets a new password for whoever knows the old one. Opens a transaction."""
    if not passwords.matches(old, _hash_of(conn, member.id)):
        raise Forbidden("that isn't your password")
    _set_password(conn, member.id, new)


def ask_for_reset(conn, email):
    """Mails a link to reset the password. An unknown address gets no mail, and the caller isn't told."""
    member = members.by_email(conn, email)
    if member is not None and member.active:
        link = links.make("reset", member.id, hours=config.RESET_LINK_HOURS)
        mail.send(conn, member.email, "Your new password", f"{config.PUBLIC_URL}/password-reset/{link}")


def reset_password(conn, link, new):
    """Sets a new password for whoever has a link. Opens a transaction."""
    member = members.load(conn, links.read(link, "reset"))
    if not member.active:
        raise Forbidden("this account isn't active")
    _set_password(conn, member.id, new)
