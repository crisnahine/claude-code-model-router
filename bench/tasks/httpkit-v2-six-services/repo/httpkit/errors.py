"""The errors httpkit raises. Every one derives from HttpkitError."""


class HttpkitError(Exception):
    """Base class of everything httpkit raises."""


class ConnectError(HttpkitError):
    """The server could not be reached, or the connection broke before a reply came."""


class RequestTimeout(HttpkitError):
    """The server did not answer within the request's timeout."""


class HttpStatusError(HttpkitError):
    """The server answered with a status of 400 or more."""

    def __init__(self, status, body=None):
        super().__init__(f"HTTP {status}")
        self.status = status
        self.body = body


class NotFoundError(HttpStatusError):
    """The server answered 404."""


class ServerError(HttpStatusError):
    """The server answered with a status of 500 or more."""
