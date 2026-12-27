"""The back office is for people who work here. Customers and visitors stop at the door, whatever the route says."""
from hire.http import Forbidden, Unauthorized

BACK_OFFICE = ("/v1/audit", "/v1/keys", "/v1/reports", "/v1/users")


def run(request):
    if not request.path.startswith(BACK_OFFICE):
        return
    if not request.caller.signed_in:
        raise Unauthorized()
    if request.caller.role == "customer":
        raise Forbidden("this is for our own people")
