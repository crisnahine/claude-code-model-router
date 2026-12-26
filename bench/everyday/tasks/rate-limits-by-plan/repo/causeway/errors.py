"""What a step raises to end a request (docs/errors.md)."""
from causeway.http import json_response


class ConfigError(Exception):
    """A config file that the gateway can't start with."""


class UpstreamError(Exception):
    """The service couldn't be reached."""


class UpstreamTimeout(UpstreamError):
    """The service took too long."""


class GatewayError(Exception):
    def __init__(self, status, code, message, headers=None):
        super().__init__(message)
        self.status, self.code, self.message, self.headers = status, code, message, headers or {}

    def response(self, request_id):
        body = {"error": {"code": self.code, "message": self.message, "request_id": request_id}}
        return json_response(self.status, body, self.headers)
