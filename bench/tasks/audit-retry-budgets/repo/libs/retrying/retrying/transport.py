"""JSON over HTTP, one request per call."""
import json
import socket
import urllib.error
import urllib.request

from .errors import TransientError

RETRYABLE = {502, 503, 504}


class Transport:
    def __init__(self, base_url, pool_size=4):
        self.base_url = base_url.rstrip("/")
        self.pool_size = pool_size

    def post(self, operation, payload, timeout):
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(f"{self.base_url}/{operation}", data=body, method="POST",
                                     headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            if exc.code in RETRYABLE:
                raise TransientError(f"HTTP {exc.code}") from exc
            raise
        except (urllib.error.URLError, socket.timeout, ConnectionError) as exc:
            raise TransientError(str(exc)) from exc
