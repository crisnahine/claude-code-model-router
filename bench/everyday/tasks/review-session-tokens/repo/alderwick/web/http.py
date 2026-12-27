"""What a handler gets and gives back."""
import dataclasses
import json
from typing import Optional

from alderwick.auth.sessions import Session
from alderwick.errors import BadRequest
from alderwick.members import Member


@dataclasses.dataclass
class Request:
    method: str
    path: str
    address: str = ""
    headers: dict = dataclasses.field(default_factory=dict)  # names in lower case
    cookies: dict = dataclasses.field(default_factory=dict)
    body: bytes = b""
    # Set by the app before the handler runs.
    member: Optional[Member] = None
    session: Optional[Session] = None  # the cookie session, for a request that came with one

    def data(self):
        """The body, which is a JSON object or empty."""
        if not self.body.strip():
            return {}
        try:
            data = json.loads(self.body)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise BadRequest("the body has to be a JSON object")
        return data

    def text(self, name):
        """A text from the body that has to be there."""
        value = self.data().get(name)
        if not isinstance(value, str) or not value:
            raise BadRequest(f"{name} is missing")
        return value


@dataclasses.dataclass
class Response:
    status: int = 200
    data: object = None  # sent as JSON, or as it is when it is bytes
    content_type: str = "application/json"
    cookies: dict = dataclasses.field(default_factory=dict)  # None as a value drops the cookie

    def encoded(self):
        if isinstance(self.data, bytes):
            return self.data
        return json.dumps({} if self.data is None else self.data).encode("utf-8")
