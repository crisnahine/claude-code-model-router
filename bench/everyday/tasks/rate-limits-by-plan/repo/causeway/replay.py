"""Puts a file of requests through a gateway: one JSON object on each line, with at, method, path, key, and maybe query and
body. The key is the id of a key in the config. No service is called; every request that gets that far is answered with 200."""
import json
from collections import Counter

from causeway import clock
from causeway.gateway import Gateway
from causeway.http import Request, json_response


def requests(lines, config):
    tokens = {key.id: key.token for customer in config.customers.values() for key in customer.keys}
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        item = json.loads(line)
        headers = {}
        if item.get("key"):
            if item["key"] not in tokens:
                raise ValueError(f"line {number}: there is no key {item['key']!r}")
            headers["Authorization"] = "Bearer " + tokens[item["key"]]
        body = b""
        if "body" in item:
            headers["Content-Type"] = "application/json"
            body = json.dumps(item["body"]).encode("utf-8")
        yield clock.parse(item["at"]), Request(item["method"], item["path"], item.get("query", {}), headers, body)


def replay(lines, config):
    """The gateway after the requests, and how many had each status."""
    gateway = Gateway(config, send=lambda service, request, now: json_response(200, {"service": service}))
    statuses = Counter()
    for now, request in requests(lines, config):
        statuses[gateway.handle(request, now).status] += 1
    return gateway, statuses
