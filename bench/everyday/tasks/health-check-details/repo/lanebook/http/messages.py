"""Requests and responses, without any server in them."""
import json
from dataclasses import dataclass, field
from typing import Dict

from lanebook.errors import ApiError


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)  # names in lower case
    body: bytes = b""

    def who(self, tokens):
        """Who sends it, by the token, or None without a token."""
        text = self.headers.get("authorization")
        if text is None:
            return None
        kind, _, token = text.partition(" ")
        if kind.lower() != "bearer" or token.strip() not in tokens:
            raise ApiError("no_token", "we don't know this token")
        return tokens[token.strip()]

    def fields(self, **kinds):
        """The fields of the JSON body, each with the type that it must have."""
        try:
            data = json.loads(self.body)
        except ValueError:
            raise ApiError("bad_request", "the body isn't JSON") from None
        if not isinstance(data, dict):
            raise ApiError("bad_request", "the body isn't a JSON object")
        for name, kind in kinds.items():
            if type(data.get(name)) is not kind or data[name] == "":
                raise ApiError("bad_request", f"{name} is missing or has the wrong form")
        return [data[name] for name in kinds]


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes
    headers: Dict[str, str] = field(default_factory=dict)


def json_response(status, data):
    return Response(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                    {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"})


def error_response(error):
    return json_response(error.status, {"error": {"code": error.code, "message": error.message}})
