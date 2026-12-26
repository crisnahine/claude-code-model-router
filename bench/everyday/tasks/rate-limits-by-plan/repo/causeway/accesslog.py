"""The access log (docs/logging.md)."""
import json
from collections import deque

from causeway import clock

KEPT = 10_000


class AccessLog:
    def __init__(self, write=None):
        self.write = write
        self.lines = deque(maxlen=KEPT)

    def add(self, now, request_id, request, response, customer=None, key=None, cached=False):
        line = {"at": clock.stamp(now), "id": request_id, "method": request.method, "path": request.path,
                "status": response.status, "customer": customer.id if customer else None, "key": key.id if key else None,
                "cached": cached}
        self.lines.append(line)
        if self.write is not None:
            self.write(json.dumps(line, separators=(",", ":")))

    def of_customer(self, customer_id):
        return [line for line in self.lines if line["customer"] == customer_id]
