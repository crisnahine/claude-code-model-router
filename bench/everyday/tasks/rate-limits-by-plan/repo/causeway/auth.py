"""Finds the customer and the key of a request, and checks that the key may be used."""
from causeway import clock
from causeway.errors import GatewayError


class Auth:
    def __init__(self, customers):
        self.by_token = {key.token: (customer, key) for customer in customers.values() for key in customer.keys}

    def token(self, request):
        scheme, _, token = (request.header("Authorization") or "").partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            return token.strip()
        # For <img> tags, which can't send a header
        return request.query.get("key") or None

    def find(self, request):
        """(customer, key) of the token in the request, or (None, None)."""
        return self.by_token.get(self.token(request), (None, None))

    def check(self, request, route, now):
        """(customer, key) for a request that may go on. On a route without a scope they can be None."""
        if route.scope is None:
            return self.find(request)
        if self.token(request) is None:
            raise GatewayError(401, "key_missing", "Send your key in the Authorization header.")
        customer, key = self.find(request)
        if customer is None:
            raise GatewayError(401, "key_unknown", "We don't know this key.")
        if key.status == "revoked":
            raise GatewayError(401, "key_revoked", "This key was revoked.")
        if key.expires is not None and clock.day(now) > key.expires:
            raise GatewayError(401, "key_expired", f"The key expired on {key.expires}.")
        if customer.status == "suspended":
            raise GatewayError(403, "customer_suspended", "This account is suspended. Please talk to billing.")
        if route.scope not in key.scopes:
            raise GatewayError(403, "scope_missing", f"This key has no access to {route.scope}.")
        return customer, key
