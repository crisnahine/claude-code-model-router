"""Requests that leave this process. Everything that talks to another server does it through a transport, so that a
test can put its own in place."""
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Dict


class TransportError(Exception):
    """No answer came: the name didn't resolve, the connection was refused or lost, or the time ran out."""


@dataclass(frozen=True)
class Response:
    """An answer. The names in `headers` are in lower case."""
    status: int
    headers: Dict[str, str] = field(default_factory=dict)
    body: bytes = b""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpTransport:
    """The real one. It follows no redirects: a 3xx is an answer like any other."""

    LONGEST_BODY = 64 * 1024

    def __init__(self):
        self._opener = urllib.request.build_opener(_NoRedirect)

    def post(self, url, headers, body, timeout):
        """POST the bytes of `body` and return the Response, whatever its status. Raises TransportError when no
        answer came within `timeout` seconds."""
        request = urllib.request.Request(url, data=body, headers=dict(headers), method="POST")
        try:
            with self._opener.open(request, timeout=timeout) as answer:
                return self._response(answer)
        except urllib.error.HTTPError as answer:
            with answer:
                return self._response(answer)
        except (urllib.error.URLError, socket.timeout, OSError) as why:
            raise TransportError(str(why)) from why

    def _response(self, answer):
        return Response(answer.getcode(), {name.lower(): value for name, value in answer.headers.items()},
                        answer.read(self.LONGEST_BODY))
