"""The path of a request (docs/architecture.md)."""
from causeway import cors, upstreams, validation
from causeway.accesslog import AccessLog
from causeway.auth import Auth
from causeway.cache import Cache
from causeway.errors import GatewayError, UpstreamError, UpstreamTimeout
from causeway.limits import Limits
from causeway.router import Router


class Gateway:
    def __init__(self, config, send=upstreams.send, write_log=None):
        self.config = config
        self.send = send
        self.router = Router(config.routes)
        self.auth = Auth(config.customers)
        self.cache = Cache()
        self.limits = Limits(config.customers)
        self.log = AccessLog(write_log)
        self.count = 0

    def handle(self, request, now):
        """The response to a request that came at `now`."""
        self.count += 1
        request_id = f"r-{self.count:06d}"
        customer = key = charge = None
        cached = False
        if cors.is_preflight(request):
            response = cors.preflight(request, self.router)
        else:
            try:
                route = self.router.match(request.method, request.path)
                customer, key = self.auth.check(request, route, now)
                validation.check(request)
                response = self.cache.get(request, now)
                charge = self.limits.charge(customer, key, route, request, response is not None, now)
                cached = response is not None
                if not cached:
                    response = self.call(route, request, now)
                    self.cache.put(request, route, response, now)
            except GatewayError as error:
                response = error.response(request_id)
        if charge is not None:
            if response.status >= 500:
                charge.give_back()
            response = response.with_headers(charge.headers())
        response = response.with_headers({"X-Request-Id": request_id, **cors.headers(request)})
        self.log.add(now, request_id, request, response, customer, key, cached)
        return response

    def call(self, route, request, now):
        try:
            return self.send(route.service, request, now)
        except UpstreamTimeout:
            raise GatewayError(504, "upstream_timeout", f"The {route.service} service took too long.") from None
        except UpstreamError:
            raise GatewayError(502, "upstream_failed", f"The {route.service} service can't be reached.") from None
