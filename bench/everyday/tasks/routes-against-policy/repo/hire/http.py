"""Requests, responses and the errors that handlers and middleware raise."""
import json
import uuid


class HttpError(Exception):
    status = 500
    code = "error"

    def __init__(self, message="", **details):
        super().__init__(message or self.code)
        self.message = message or self.code.replace("_", " ")
        self.details = details

    def response(self):
        body = {"error": self.code, "message": self.message}
        if self.details:
            body["details"] = self.details
        return Response(body, self.status)


class BadRequest(HttpError):
    status, code = 400, "bad_request"


class Unauthorized(HttpError):
    status, code = 401, "sign_in_first"


class Forbidden(HttpError):
    status, code = 403, "not_allowed"


class NotFound(HttpError):
    status, code = 404, "not_found"


class MethodNotAllowed(HttpError):
    status, code = 405, "method_not_allowed"


class Conflict(HttpError):
    status, code = 409, "conflict"


class Unavailable(HttpError):
    status, code = 503, "unavailable"


class Request:
    """One call. Middleware fills in `caller`, and the app fills in `store` and `settings`."""

    def __init__(self, method, path, query=None, headers=None, body=None):
        self.method = method.upper()
        self.path = path.rstrip("/") or "/"
        self.query = dict(query or {})
        self.headers = {name.lower(): value for name, value in (headers or {}).items()}
        self.body = body if body is not None else {}
        self.id = self.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        self.caller = None
        self.store = None
        self.settings = None

    def field(self, name, kind=str, required=True, default=None):
        """A field of the JSON body, checked for its type."""
        value = self.body.get(name) if isinstance(self.body, dict) else None
        if value is None:
            if required:
                raise BadRequest(f"{name} is missing", field=name)
            return default
        if kind is int and isinstance(value, bool) or not isinstance(value, kind):
            raise BadRequest(f"{name} has the wrong type", field=name)
        return value


class Response:
    def __init__(self, body=None, status=200, headers=None, content_type="application/json"):
        self.body = body
        self.status = status
        self.headers = dict(headers or {})
        self.content_type = content_type

    def encode(self):
        if self.body is None:
            return b""
        if isinstance(self.body, bytes):
            return self.body
        return json.dumps(self.body, default=str, sort_keys=True).encode("utf-8")
