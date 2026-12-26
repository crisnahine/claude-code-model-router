"""The table service itself, over HTTP. Each method is one request, and so one trip over the line to Harwick."""
import json
import urllib.error
import urllib.request

SECONDS = 20


class RemoteBackend:
    def __init__(self, address, key=None):
        self.address = address.rstrip("/")
        self.key = key
        self.calls = 0

    def _ask(self, verb, table, body):
        self.calls += 1
        request = urllib.request.Request(f"{self.address}/v1/{table}/{verb}", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
        if self.key:
            request.add_header("X-Table-Key", self.key)
        try:
            with urllib.request.urlopen(request, timeout=SECONDS) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as err:
            if err.code == 422:
                raise ValueError(json.load(err)["error"]) from None
            raise

    def read(self, table, ids):
        return self._ask("read", table, {"ids": list(ids)})["rows"]

    def scan(self, table, index, low=None, high=None, limit=500, after=None):
        answer = self._ask("scan", table, {"index": index, "low": low, "high": high, "limit": limit, "after": after})
        return answer["rows"], answer["next"]

    def put(self, table, row):
        self._ask("put", table, {"row": row})

    def remove(self, table, row_id):
        self._ask("remove", table, {"id": row_id})
