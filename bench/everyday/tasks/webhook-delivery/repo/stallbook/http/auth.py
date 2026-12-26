"""Who may call what. A token stands for a caller with a role, and a role can do all that the ones before it can."""
import hmac

from stallbook.errors import Forbidden, Unauthorized

ROLES = ("viewer", "clerk", "manager")


def caller(request, tokens):
    """(name, role) of the token in the Authorization header."""
    given = request.header("Authorization") or ""
    scheme, _, token = given.partition(" ")
    if scheme.lower() == "bearer" and token:
        for known, who in tokens.items():
            if hmac.compare_digest(known.encode("utf-8"), token.strip().encode("utf-8")):
                return who
    raise Unauthorized("a valid token is needed")


def check_role(role, needed):
    if ROLES.index(role) < ROLES.index(needed):
        raise Forbidden(f"this needs the role {needed}")
