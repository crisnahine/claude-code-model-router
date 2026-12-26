from lido.errors import PaymentError
from lido.routes import customer_of, field
from lido.services import memberships
from lido.web.router import accepted, ok, route


@route("GET", "/v1/memberships/{membership_id}")
def show(app, request, membership_id):
    membership = memberships.find(app, membership_id, customer_of(request))
    return ok("membership.found", id=membership_id, status=membership["status"], valid_until=membership["valid_until"])


@route("POST", "/v1/memberships/{membership_id}/renew", errors={PaymentError: (402, "membership.not_renewed")})
def renew(app, request, membership_id):
    renewal = memberships.renew(app, membership_id, customer_of(request), field(request, "months", int))
    answer = ok if renewal.settled else accepted
    key = "membership.renewed" if renewal.settled else "membership.renewal_pending"
    return answer(key, id=membership_id, valid_until=renewal.valid_until)


@route("POST", "/v1/memberships/{membership_id}/cancel")
def cancel(app, request, membership_id):
    membership = memberships.cancel(app, membership_id, customer_of(request))
    return ok("membership.cancelled", id=membership_id, valid_until=membership["valid_until"])
