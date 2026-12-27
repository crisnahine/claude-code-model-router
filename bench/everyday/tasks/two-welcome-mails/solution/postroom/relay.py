"""Pennant's interface (docs/relay.md) over a transport."""
import json
from urllib.parse import urlencode

from .config import SENDER


class Refused(Exception):
    """The relay will never accept this message."""


class TryLater(Exception):
    """The relay didn't accept the message now, or gave no answer. `wait` is what it asked for, in seconds."""

    def __init__(self, why: str, wait: float = 0):
        super().__init__(why)
        self.wait = wait


def key(mail: dict) -> str:
    """The same for each request that hands over this mail."""
    return f"postroom-{mail['id']}"


class Relay:
    def __init__(self, transport):
        self.transport = transport

    def send(self, mail: dict) -> str:
        """Hands a mail over and gives the ID that the relay has for it."""
        body = {"from": SENDER, "to": mail["email"], "subject": mail["subject"], "text": mail["text"]}
        return self._ask("POST", "/v3/messages", {"content-type": "application/json", "idempotency-key": key(mail)},
                         json.dumps(body, sort_keys=True).encode())["id"]

    def accepted(self, with_key: str) -> list:
        """What the relay accepted with this key, the oldest first."""
        return self._ask("GET", "/v3/messages?" + urlencode({"key": with_key}))["messages"]

    def _ask(self, method: str, path: str, headers=None, body: bytes = b"") -> dict:
        try:
            status, answer_headers, answer = self.transport(method, path, headers or {}, body)
        except TimeoutError:
            raise TryLater("no answer") from None
        if status in (200, 202):
            return json.loads(answer)
        if status == 429 or status >= 500:
            wait = answer_headers.get("retry-after", "")
            raise TryLater(f"relay said {status}", int(wait) if wait.isdigit() else 0)
        raise Refused(f"relay said {status}")
