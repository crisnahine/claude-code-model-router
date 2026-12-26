"""The phones' book itself, over HTTP. Its answers are those of docs/books.md, as JSON."""
import json
import urllib.error
import urllib.request

from . import errors
from .memory import on_a_phone

SECONDS = 30


class RoundsService:
    def __init__(self, address, key):
        self.address = address.rstrip("/")
        self.key = key

    def _ask(self, verb, **body):
        request = urllib.request.Request(f"{self.address}/rounds/2/{verb}", json.dumps(body).encode(),
                                         {"Content-Type": "application/json", "X-Rounds-Key": self.key})
        try:
            with urllib.request.urlopen(request, timeout=SECONDS) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as err:
            kind = {410: errors.TokenExpired, 412: errors.Stale, 423: errors.Locked}.get(err.code)
            if kind is None:
                raise errors.BookError(f"rounds answered {err.code} to {verb}") from None
            raise kind(json.load(err).get("text", "")) from None
        except OSError as err:
            raise errors.BookError(f"rounds can't be reached: {err}") from None

    def changes(self, token=None):
        return self._ask("changes", token=token)

    def get(self, entry_id):
        return self._ask("get", id=entry_id)["entry"]

    def kept(self, fields):
        return on_a_phone(fields)

    def create(self, fields, changed=None):
        return self._ask("create", fields=fields, changed=changed or {})["entry"]

    def update(self, entry_id, rev, fields, changed=None):
        return self._ask("update", id=entry_id, rev=rev, fields=fields, changed=changed or {})["entry"]

    def delete(self, entry_id, rev):
        self._ask("delete", id=entry_id, rev=rev)
