"""What managers do with members and guests."""
from alderwick import invitations, members
from alderwick.errors import Conflict
from alderwick.web.http import Response
from alderwick.web.routing import MANAGER, OPEN, route


@route("POST", "/members/{id}/deactivate", MANAGER)
def deactivate(app, request, member_id):
    if int(member_id) == request.member.id:
        raise Conflict("ask another manager to deactivate you")
    members.deactivate(app.conn, int(member_id))
    return Response(200)


@route("POST", "/members/{id}/role", MANAGER)
def set_role(app, request, member_id):
    if int(member_id) == request.member.id:
        raise Conflict("ask another manager to change your role")
    members.set_role(app.conn, int(member_id), request.text("role"))
    return Response(200)


@route("POST", "/invitations", MANAGER)
def invite(app, request):
    invitation = invitations.invite(app.conn, request.member, request.text("email"), request.text("plan"))
    return Response(201, {"id": invitation})


@route("POST", "/invitations/{link}", OPEN)
def accept(app, request, link):
    member = invitations.accept(app.conn, link, request.text("name"), request.text("password"))
    return Response(201, {"id": member.id, "email": member.email})
