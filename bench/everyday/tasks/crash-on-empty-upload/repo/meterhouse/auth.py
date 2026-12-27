"""Who is asking, and what their role lets them do."""
from meterhouse.errors import Refused

RIGHTS = {
    "reader": frozenset({"view"}),
    "clerk": frozenset({"view", "upload"}),
    "manager": frozenset({"view", "upload", "bill"}),
}


def person(store, request, today):
    """The person whose token came with the request."""
    scheme, _, token = request.header("Authorization").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise Refused("not_signed_in")
    found = store.person_with(token.strip(), today)
    if found is None:
        raise Refused("not_signed_in")
    return found


def require(store, request, right, today):
    who = person(store, request, today)
    if right not in RIGHTS[who["role"]]:
        raise Refused("not_allowed")
    return who
