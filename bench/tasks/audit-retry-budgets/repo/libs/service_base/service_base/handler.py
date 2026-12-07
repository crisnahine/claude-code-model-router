"""The base of every request handler."""
import datetime
from dataclasses import dataclass


@dataclass
class Response:
    status: int
    body: dict


class Handler:
    """A request still running when its deadline passes is cancelled and answered with a 504."""

    route = ""
    deadline_seconds = 10

    def __init__(self, ctx):
        self.ctx = ctx
        self.log = ctx.logger(type(self).__name__)

    def deadline(self):
        """Seconds this handler may take: `handlers.<class name>` in the merged settings first, then the class."""
        override = self.ctx.settings.get("handlers", {}).get(type(self).__name__, {})
        if "deadline_ms" in override:
            return override["deadline_ms"] / 1000
        if "deadline_seconds" in override:
            return override["deadline_seconds"]
        for klass in type(self).__mro__:
            if "deadline_ms" in vars(klass):
                return klass.deadline_ms / 1000
            if "deadline_seconds" in vars(klass):
                return klass.deadline_seconds
        raise AssertionError("Handler sets deadline_seconds")

    def now(self):
        return datetime.datetime.now(datetime.timezone.utc).isoformat()

    def respond(self, status, body):
        return Response(status, body)

    def handle(self, request):
        raise NotImplementedError
