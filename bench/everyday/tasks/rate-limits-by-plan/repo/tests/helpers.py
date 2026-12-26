"""What the tests share: a gateway on the real config, with services that answer from a list."""
import json

from causeway import clock, config
from causeway.gateway import Gateway
from causeway.http import Request, json_response

NOW = clock.parse("2027-02-03T07:15:02.250Z")
CONFIG = config.load()
TOKENS = {key.id: key.token for customer in CONFIG.customers.values() for key in customer.keys}


class Services:
    """Answers with 200, or with what `answers` has for the next calls: a Response, or an exception to raise."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, service, request, now):
        self.calls.append((service, request.target()))
        answer = self.answers.pop(0) if self.answers else json_response(200, {"service": service})
        if isinstance(answer, Exception):
            raise answer
        return answer


def gateway(*answers):
    """(gateway, services)"""
    services = Services(*answers)
    return Gateway(CONFIG, services), services


def request(path, key=None, method="GET", body=None, headers=None, **query):
    headers = dict(headers or {})
    if key:
        headers["Authorization"] = "Bearer " + TOKENS[key]
    data = b""
    if body is not None:
        headers.setdefault("Content-Type", "application/json")
        data = json.dumps(body).encode("utf-8")
    return Request(method, path, query, headers, data)


def code(response):
    return json.loads(response.body.decode("utf-8"))["error"]["code"]
