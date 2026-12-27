"""One HTTP request to a provider."""
import http.client
import json
import socket
from urllib.parse import urlsplit

from lido.errors import ConnectTimeout, ProviderFault, ProviderRefusal, ReadTimeout


class HttpTransport:
    """Sends a request once. Trying again is not its business."""

    def send(self, provider: str, method: str, url: str, headers: dict, body, timeouts: tuple) -> dict:
        """The JSON of the answer. `timeouts` has the seconds to wait for the connection and, after that, for the answer."""
        connect, read = timeouts
        parts = urlsplit(url)
        connection = http.client.HTTPSConnection(parts.netloc, timeout=connect)
        try:
            try:
                connection.connect()
            except (socket.timeout, OSError) as exc:
                raise ConnectTimeout(provider, f"no connection: {exc}") from exc
            connection.sock.settimeout(read)
            raw = None if body is None else json.dumps(body).encode("utf-8")
            target = parts.path + (f"?{parts.query}" if parts.query else "")
            try:
                connection.request(method, target, raw, {"Content-Type": "application/json", **headers})
                answer = connection.getresponse()
                content = answer.read()
            except (socket.timeout, OSError, http.client.HTTPException) as exc:
                raise ReadTimeout(provider, f"no answer: {exc}") from exc
        finally:
            connection.close()
        return unpack(provider, answer.status, content)


def unpack(provider: str, status: int, content: bytes) -> dict:
    """The body of a good answer. The others become exceptions."""
    if status >= 500:
        raise ProviderFault(provider, f"HTTP {status}")
    try:
        body = json.loads(content or b"{}")
    except ValueError as exc:
        raise ProviderFault(provider, "an answer that isn't JSON") from exc
    if status >= 400:
        raise ProviderRefusal(provider, str(body.get("code", status)))
    return body
