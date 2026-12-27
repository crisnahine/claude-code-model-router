"""API keys for our own programs."""
import secrets

from hire.access import permission, requires
from hire.http import NotFound, Response
from hire.middleware.authenticate import digest
from hire.routing import Group

group = Group("/v1/keys", default=permission("keys.read"))


@group.get()
def list_keys(request):
    return Response({"keys": [{k: v for k, v in key.items() if k != "secret"} for key in request.store.keys.find()]})


@group.post()
@requires("keys.write")
def create_key(request):
    """The secret is in this answer and nowhere else. We keep its digest."""
    secret = "hk_" + secrets.token_urlsafe(30)
    key = request.store.keys.add(name=request.field("name"), secret=digest(secret), revoked=False,
                                 created=request.store.today().isoformat())
    request.store.note(request, "key.create", key["id"])
    return Response({"id": key["id"], "name": key["name"], "secret": secret}, 201)


@group.delete("/{key_id}")
@requires("keys.write")
def revoke_key(request, key_id):
    key = request.store.keys.get(key_id)
    if key is None:
        raise NotFound("no such key")
    key["revoked"] = True
    request.store.note(request, "key.revoke", key_id)
    return Response(status=204)
