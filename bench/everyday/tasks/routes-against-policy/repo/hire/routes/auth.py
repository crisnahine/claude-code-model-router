"""Signing in and out."""
import datetime as dt
import secrets

from hire import passwords
from hire.access import SIGNED_IN, everyone
from hire.http import Response, Unauthorized
from hire.middleware.authenticate import digest
from hire.routing import Group

group = Group("/v1/auth", default=SIGNED_IN)


@group.post("/login")
@everyone
def login(request):
    email = request.field("email").strip().lower()
    password = request.field("password")
    user = request.store.users.first(email=email)
    if user is None or not user["active"] or not passwords.matches(password, user["password"]):
        raise Unauthorized("wrong email or password")
    token = secrets.token_urlsafe(24)
    ends = request.store.now() + dt.timedelta(hours=request.settings.session_hours)
    request.store.sessions.add(token=digest(token), user_id=user["id"], started_at=request.store.now(), expires_at=ends,
                               agent=request.headers.get("user-agent", ""))
    return Response({"token": token, "expires_at": ends.isoformat(), "role": user["role"]}, 201)


@group.post("/logout")
def logout(request):
    _, _, token = request.headers.get("authorization", "").partition(" ")
    session = request.store.sessions.first(token=digest(token))
    if session:
        request.store.sessions.remove(session["id"])
    return Response(status=204)


@group.get("/me")
def me(request):
    caller = request.caller
    return Response({"role": caller.role, "id": caller.user_id, "name": caller.name, "customer_id": caller.customer_id,
                     "depot_id": caller.depot_id})
