"""Calls the app without a server, as one of the demo users."""
import datetime as dt

from hire import seed
from hire.app import App
from hire.http import Request
from hire.settings import load
from hire.store import Store

TODAY = dt.date(2025, 10, 3)


class Client:
    def __init__(self, environment="development"):
        self.app = App(load(environment), Store(today=TODAY))
        self.tokens = {}

    def call(self, method, path, body=None, email=None, headers=None, **query):
        headers = dict(headers or {})
        if email:
            headers["Authorization"] = f"Bearer {self.token(email)}"
        return self.app.handle(Request(method, path, query, headers, body))

    def token(self, email):
        if email not in self.tokens:
            answer = self.call("POST", "/v1/auth/login", {"email": email, "password": seed.DEMO_PASSWORD})
            self.tokens[email] = answer.body["token"]
        return self.tokens[email]


TILDA = "tilda@marchbank-roofing.example"
OSRIC = "osric@fennimore-gardens.example"
JORY = "jory@hollowmere.example"
CORMAC = "cormac@hollowmere.example"
FREYA = "freya@hollowmere.example"
