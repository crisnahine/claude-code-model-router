"""Calls the services behind the gateway over HTTP."""
import http.client
import socket

from causeway.errors import UpstreamError, UpstreamTimeout
from causeway.http import Response, json_response

HOSTS = {"catalog": "catalog.internal:8080", "tiles": "tiles.internal:8080", "search": "search.internal:8080",
         "terrain": "terrain.internal:8080", "routing": "routing.internal:8080", "exports": "exports.internal:8080",
         "accounts": "accounts.internal:8080"}
TIMEOUT = {"routing": 20, "exports": 20}
DROPPED = ("connection", "keep-alive", "transfer-encoding", "content-length", "server", "date")


def send(service, request, now):
    """The answer of a service. The routes of the gateway itself are answered here."""
    if service == "gateway":
        return json_response(200, {"status": "ok"})
    connection = http.client.HTTPConnection(HOSTS[service], timeout=TIMEOUT.get(service, 5))
    try:
        headers = {name: value for name, value in request.headers.items() if name.lower() != "authorization"}
        connection.request(request.method, request.target(), request.body or None, headers)
        answer = connection.getresponse()
        kept = {name: value for name, value in answer.getheaders() if name.lower() not in DROPPED}
        return Response(answer.status, kept, answer.read())
    except socket.timeout:
        raise UpstreamTimeout(service) from None
    except (OSError, http.client.HTTPException) as error:
        raise UpstreamError(f"{service}: {error}") from None
    finally:
        connection.close()
