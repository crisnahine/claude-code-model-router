"""Accounts of people: customers and colleagues."""
from hire import passwords
from hire.access import only, permission, requires
from hire.http import BadRequest, Conflict, NotFound, Response
from hire.roles import ROLES
from hire.routing import Group

group = Group("/v1/users", default=permission("users.read"))

HIDDEN = ("password",)


def shown(user):
    return {k: v for k, v in user.items() if k not in HIDDEN}


def load(request, user_id):
    user = request.store.users.get(user_id)
    if user is None:
        raise NotFound("no such user")
    return user


def role_field(request):
    role = request.field("role")
    if role not in ROLES or role in ("anonymous", "service"):
        raise BadRequest("no such role", field="role")
    return role


@group.get()
def list_users(request):
    role = request.query.get("role")
    return Response({"users": [shown(u) for u in request.store.users.find(**({"role": role} if role else {}))]})


@group.post()
@requires("users.write")
def add_user(request):
    email = request.field("email").strip().lower()
    if request.store.users.first(email=email):
        raise Conflict("this email has an account")
    role = role_field(request)
    customer_id = request.field("customer_id", required=role == "customer")
    if role == "customer" and request.store.customers.get(customer_id) is None:
        raise BadRequest("no such customer", field="customer_id")
    user = request.store.users.add(role=role, name=request.field("name"), email=email, active=True,
                                   password=passwords.make(request.field("password")), customer_id=customer_id,
                                   depot_id=request.field("depot_id", required=False))
    request.store.note(request, f"user.add {role}", user["id"])
    return Response(shown(user), 201)


@group.patch("/{user_id}/role")
@only("admin")
def change_role(request, user_id):
    user = load(request, user_id)
    role = role_field(request)
    if user_id == request.caller.user_id:
        raise Conflict("nobody changes their own role")
    request.store.note(request, f"user.role {user['role']} -> {role}", user_id)
    user["role"] = role
    return Response(shown(user))


@group.get("/{user_id}/sessions")
@only("admin")
def list_sessions(request, user_id):
    """Where somebody is signed in, without the tokens."""
    load(request, user_id)
    return Response({"sessions": [{"id": s["id"], "started_at": s["started_at"].isoformat(),
                                   "expires_at": s["expires_at"].isoformat(), "agent": s["agent"]}
                                  for s in request.store.sessions.find(user_id=user_id)]})
