"""The member's own account, calendar and invoices."""
from alderwick import accounts, calendar_feed, clock, config, invoices, members
from alderwick.auth import links
from alderwick.errors import NotFound
from alderwick.web.http import Response
from alderwick.web.routing import MEMBER, OPEN, route


@route("GET", "/me", MEMBER)
def me(app, request):
    member = request.member
    return Response(200, {"id": member.id, "name": member.name, "email": member.email, "role": member.role,
                          "plan": member.plan})


@route("POST", "/me/password", MEMBER)
def change_password(app, request):
    """The apps send the member to the sign-in page after this."""
    accounts.change_password(app.conn, request.member, request.text("old"), request.text("new"))
    return Response(200)


@route("POST", "/password-reset", OPEN)
def ask_for_reset(app, request):
    accounts.ask_for_reset(app.conn, request.text("email"))
    return Response(202)


@route("POST", "/password-reset/{link}", OPEN)
def reset_password(app, request, link):
    accounts.reset_password(app.conn, link, request.text("new"))
    return Response(200)


@route("GET", "/me/calendar-link", MEMBER)
def calendar_link(app, request):
    link = links.make("calendar", request.member.id, hours=24 * config.CALENDAR_LINK_DAYS)
    return Response(200, {"url": f"{config.PUBLIC_URL}/calendar/{link}.ics",
                          "good_until": clock.text(clock.in_days(config.CALENDAR_LINK_DAYS))})


@route("GET", "/calendar/{link}.ics", OPEN)
def calendar(app, request, link):
    """For programs that can't sign in. The link says whose calendar it is."""
    member = members.load(app.conn, links.read(link, "calendar"))
    if not member.active:
        raise NotFound("this calendar is no more")
    return Response(200, calendar_feed.feed(app.conn, member), content_type="text/calendar; charset=utf-8")


@route("GET", "/invoices", MEMBER)
def own_invoices(app, request):
    return Response(200, {"invoices": invoices.of_member(app.conn, request.member.id)})
