"""Signing in and out (docs/sessions.md)."""
from alderwick import accounts, config
from alderwick.auth import sessions, token_sessions
from alderwick.db import transaction
from alderwick.errors import BadRequest
from alderwick.web.http import Response
from alderwick.web.routing import MEMBER, OPEN, route


def _pair(pair):
    return Response(
        200,
        {"access_token": pair.access, "refresh_token": pair.refresh, "expires_in": 60 * config.ACCESS_MINUTES},
    )


@route("POST", "/sign-in", OPEN)
def sign_in(app, request):
    member = accounts.sign_in(app.conn, request.text("email"), request.text("password"))
    with transaction(app.conn):
        pair = token_sessions.start(app.conn, member.id)
    return _pair(pair)


@route("POST", "/session/refresh", OPEN)
def refresh(app, request):
    return _pair(token_sessions.refresh(app.conn, request.text("refresh_token")))


@route("POST", "/session/exchange", MEMBER)
def exchange(app, request):
    """Trades the cookie that the request came with for a pair of tokens."""
    if request.session is None:
        raise BadRequest("there is no cookie session to trade in")
    with transaction(app.conn):
        pair = token_sessions.start(app.conn, request.member.id, signed_in_at=request.session.signed_in_at)
    response = _pair(pair)
    response.cookies[sessions.COOKIE] = None
    return response


@route("POST", "/sign-out", MEMBER)
def sign_out(app, request):
    if request.session is not None:
        sessions.end(app.conn, request.session)
        return Response(200, cookies={sessions.COOKIE: None})
    token_sessions.end(app.conn, request.text("refresh_token"))
    return Response(200)


@route("POST", "/sign-out-everywhere", MEMBER)
def sign_out_everywhere(app, request):
    with transaction(app.conn):
        sessions.end_all(app.conn, request.member.id)
        token_sessions.end_all(app.conn, request.member.id)
    return Response(200, cookies={sessions.COOKIE: None})


@route("GET", "/sessions", MEMBER)
def list_sessions(app, request):
    found = token_sessions.of_member(app.conn, request.member.id)
    return Response(200, {"sessions": [{"signed_in_at": began, "ends_at": ends} for began, ends in found]})
