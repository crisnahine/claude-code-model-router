"""The web service for the members' page (docs/web.md)."""
import json
import re
from pathlib import Path
from urllib.parse import parse_qs

from . import cards, search
from .errors import NotFound
from .register import Register


class App:
    """A WSGI application. It reads the register once, when it starts."""

    def __init__(self, folder):
        self.register = Register(Path(folder))

    def __call__(self, environ, start_response):
        status, body = self.answer(environ)
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        start_response(status, [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(data)))])
        return [data]

    def answer(self, environ):
        if environ.get("REQUEST_METHOD", "GET") != "GET":
            return "405 Method Not Allowed", {"error": "only GET"}
        path = environ.get("PATH_INFO", "")
        asked = parse_qs(environ.get("QUERY_STRING", ""), encoding="utf-8", errors="replace")
        if path == "/members":
            return "200 OK", self.members(asked)
        if re.fullmatch(r"/members/[^/]+", path):
            try:
                return "200 OK", search.shown(self.register.member(path.rsplit("/", 1)[1]))
            except NotFound as error:
                return "404 Not Found", {"error": str(error)}
        if re.fullmatch(r"/gate/[^/]+", path):
            holder = cards.holder(self.register.members, path.rsplit("/", 1)[1])
            return "200 OK", {"opens": holder is not None}
        return "404 Not Found", {"error": "no such page"}

    def members(self, asked):
        former = asked.get("former", ["0"])[-1] == "1"
        found = search.find(self.register.members, " ".join(asked.get("q", [])), former)
        return [search.shown(member) for member in found]
