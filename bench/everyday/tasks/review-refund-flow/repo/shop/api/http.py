"""Requests and answers, as the handlers see them."""
import dataclasses
import json
from typing import Optional

from shop.errors import BadRequest
from shop.people import Caller


@dataclasses.dataclass(frozen=True)
class Request:
    method: str
    path: str
    body: bytes = b""
    headers: dict = dataclasses.field(default_factory=dict)  # names in lower case
    query: dict = dataclasses.field(default_factory=dict)
    caller: Optional[Caller] = None

    def json(self):
        """The body as an object. An empty body is an empty object."""
        if not self.body.strip():
            return {}
        try:
            data = json.loads(self.body.decode("utf-8"))
        except ValueError:
            raise BadRequest("the body isn't JSON") from None
        if not isinstance(data, dict):
            raise BadRequest("the body isn't a JSON object")
        return data


@dataclasses.dataclass(frozen=True)
class Response:
    status: int
    data: object = None

    def encoded(self):
        return b"" if self.data is None else json.dumps(self.data, sort_keys=True).encode("utf-8")
