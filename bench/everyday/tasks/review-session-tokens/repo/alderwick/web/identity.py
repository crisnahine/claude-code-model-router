"""Who sends a request (docs/sessions.md, section 2)."""
from alderwick import members
from alderwick.auth import sessions, tokens
from alderwick.errors import Unauthorized


def identify(conn, request):
    """Sets `request.member`, and `request.session` when a cookie says who it is. Raises when nothing does."""
    header = request.headers.get("authorization")
    if header is not None:
        request.member = _by_token(conn, header)
    else:
        request.session, request.member = _by_cookie(conn, request)


def _by_token(conn, header):
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer":
        raise Unauthorized("sign in first")
    return members.load(conn, tokens.read(token.strip()))


def _by_cookie(conn, request):
    value = request.cookies.get(sessions.COOKIE)
    session = sessions.find(conn, value) if value else None
    if session is None:
        raise Unauthorized("sign in first")
    member = members.load(conn, session.member_id)
    if not member.active:
        raise Unauthorized("this account isn't active")
    return session, member
