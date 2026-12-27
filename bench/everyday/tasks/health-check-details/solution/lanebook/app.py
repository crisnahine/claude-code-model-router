"""The application. Everything from outside comes in through the constructor; `handle` answers one request."""
import traceback

from lanebook.errors import ApiError, SettingsError
from lanebook.health import Health
from lanebook.http import routes_bookings, routes_health, routes_passes, routes_timetable
from lanebook.http.messages import error_response
from lanebook.http.router import Router


class App:
    """`clock` returns the time now, as in clock.py. `probes` has a function for each dependency in the settings, by its
    name, as in probes.py. `tokens` says who a token belongs to: kiosk, turnstile or office."""

    def __init__(self, settings, store, clock, probes, tokens, log=lambda text: None):
        names = {dependency.name for dependency in settings.dependencies}
        if set(probes) != names:
            raise SettingsError(f"probes and dependencies differ: {', '.join(sorted(set(probes) ^ names))}")
        self.settings, self.store, self.clock, self.probes = settings, store, clock, probes
        self.tokens, self.log = tokens, log
        self.health = Health(settings.dependencies, probes, clock)
        self.router = Router()
        for module in (routes_health, routes_timetable, routes_bookings, routes_passes):
            module.add_routes(self.router)

    def handle(self, request):
        try:
            route, values = self.router.find(request.method, request.path)
            route.check(request.who(self.tokens))
            return route.handler(self, request, **values)
        except ApiError as error:
            return error_response(error)
        except Exception:
            self.log(traceback.format_exc())
            return error_response(ApiError("internal", "something went wrong here"))
