"""Puts the application together and answers requests."""
import logging

from hire import access, settings as settings_module
from hire.http import HttpError
from hire.middleware import auditors, authenticate, back_office, read_only, service_keys
from hire.routes import GROUPS
from hire.routing import Route, Router
from hire.store import Store

log = logging.getLogger("hire")

# In this order. Each one gets the request and either returns or raises an HttpError.
MIDDLEWARE = (
    authenticate.run,
    read_only.run,
    service_keys.run,
    auditors.run,
    back_office.run,
)


class App:
    def __init__(self, settings=None, store=None):
        self.settings = settings or settings_module.load()
        self.store = store or Store()
        self.router = Router(GROUPS)
        # The groups are shared by every App in the process, and overrides belong to one.
        self.router.routes = [Route(r.method, r.path, r.handler, r.default) for r in self.router.routes]
        access.apply_overrides(self.router.routes, self.settings.access)

    def handle(self, request):
        request.store = self.store
        request.settings = self.settings
        try:
            for step in MIDDLEWARE:
                step(request)
            route, params = self.router.find(request.method, request.path)
            access.enforce(route, request.caller)
            response = route.handler(request, **params)
        except HttpError as error:
            response = error.response()
        response.headers.setdefault("X-Request-Id", request.id)
        log.info("%s %s %s %s %s", request.id, request.caller.label() if request.caller else "-", request.method,
                 request.path, response.status)
        return response
