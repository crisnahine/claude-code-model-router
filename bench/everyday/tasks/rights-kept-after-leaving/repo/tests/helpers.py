"""A small firm for the tests. Run them from the repository's root."""
from pathlib import Path

from gatehouse.directory import Directory
from gatehouse.service import Gatehouse

ROOT = Path(__file__).resolve().parent.parent
START = 1_796_371_200


class Clock:
    def __init__(self, now=START):
        self.now = now

    def __call__(self):
        return self.now


def firm():
    """ann, ben and cleo are staff, gil is a guest. site > crew > night, and all three have a folder."""
    return {
        "people": {"ann": {"name": "Ann"}, "ben": {"name": "Ben"}, "cleo": {"name": "Cleo"},
                   "gil": {"name": "Gil", "guest": True}},
        "groups": {
            "site": {"title": "Site", "members": {"ann": None}, "subgroups": ["crew"]},
            "crew": {"title": "Crew", "members": {"ben": None, "gil": None}, "subgroups": ["night"]},
            "night": {"title": "Night", "members": {"cleo": None}},
            "office": {"title": "Office", "members": {"ann": None}},
        },
        "folders": {
            "top": {"title": "Top", "grants": {"group:office": "owner"}},
            "plans": {"title": "Plans", "parent": "top", "grants": {"group:site": "reader"}},
            "tools": {"title": "Tools", "parent": "plans", "grants": {"group:crew": "editor"}},
            "safe": {"title": "Safe", "parent": "top", "closed": True, "grants": {"person:cleo": "reader"}},
        },
    }


def service(clock=None, **more):
    return Gatehouse(Directory.from_dict(firm()), clock or Clock(), **more)
