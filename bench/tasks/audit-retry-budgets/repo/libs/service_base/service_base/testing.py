"""Fakes for handler tests."""
import logging
from types import SimpleNamespace


class FakeContext:
    def __init__(self, settings=None):
        self.settings = settings or {}
        self.database = None
        self.fakes = {}

    def logger(self, name):
        return logging.getLogger(name)

    def fake_client(self, name, default=None):
        self.fakes[name] = default or {}


def request(json=None, params=None, query=None, headers=None):
    return SimpleNamespace(json=json, params=params or {}, query=query or {}, headers=headers or {})
