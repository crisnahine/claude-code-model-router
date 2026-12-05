"""Routes requests to handlers and holds each one to its deadline."""
import concurrent.futures

from .errors import HttpError
from .handler import Response


class App:
    def __init__(self, name, ctx):
        self.name = name
        self.ctx = ctx
        self.routes = {}
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=ctx.settings.get("server", {}).get("workers", 4))

    def add(self, handler_class):
        self.routes[handler_class.route] = handler_class(self.ctx)

    def dispatch(self, route, request):
        handler = self.routes.get(route)
        if handler is None:
            return Response(404, {"error": "no such route"})
        future = self.pool.submit(handler.handle, request)
        try:
            return future.result(timeout=handler.deadline())
        except concurrent.futures.TimeoutError:
            future.cancel()
            return Response(504, {"error": "deadline passed"})
        except HttpError as exc:
            return Response(exc.status, {"error": str(exc)})
