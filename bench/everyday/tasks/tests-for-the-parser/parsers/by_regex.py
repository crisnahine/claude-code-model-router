"""Reads the search box: cuts the text into pieces first, then looks at what each piece means (docs/search.md)."""
import re
from datetime import date

from pigeonhole.terms import Query, QueryError, Term

NAMES = "from|to|tag|status|before|after|sort"
PIECE = re.compile(r'''
    (?P<sign>-(?=\S))?
    (?:(?P<name>(?ai:''' + NAMES + r''')):)?
    (?: "(?P<phrase>(?:\\["\\] | \\(?!["\\]) | [^"\\])*)(?P<end>"|\Z)
      | (?P<word>\S*) )''', re.VERBOSE)
ORDERS = {"newest", "oldest", "waiting"}
STATES = {"open", "waiting", "closed"}


def pieces(text):
    here = 0
    while True:
        here += len(text[here:]) - len(text[here:].lstrip())
        if here >= len(text):
            return
        found = PIECE.match(text, here)
        if found["phrase"] is not None and not found["end"]:
            raise QueryError("no closing quote", found.start("phrase") - 1)
        yield found
        here = found.end()


def meaning(found):
    """(field, values) for a piece, or None for an empty phrase."""
    name = (found["name"] or "text").lower()
    if found["phrase"] is not None:
        values = [re.sub(r'\\(["\\])', r"\1", found["phrase"]).lower()]
    elif name in ("tag", "status"):
        values = found["word"].lower().split(",")
    else:
        values = [found["word"].lower()]
    values = tuple(value for n, value in enumerate(values) if value and value not in values[:n])
    if not values:
        if name == "text":
            return None
        raise QueryError("value missing", found.start())
    if name == "status" and not STATES.issuperset(values) or name == "sort" and values[0] not in ORDERS:
        raise QueryError(f"unknown {name}", found.start())
    if name in ("before", "after"):
        digits = re.match(r"([0-9]{4})-([0-9]{2})-([0-9]{2})\Z", values[0])
        try:
            values = (date(*map(int, digits.groups())),)
        except (AttributeError, ValueError):
            raise QueryError("not a day", found.start()) from None
    return name, values


def parse(text):
    order, seen = "newest", {}
    for found in list(pieces(text)):
        meant = meaning(found)
        if meant is None:
            continue
        name, values = meant
        if name == "sort":
            if found["sign"]:
                raise QueryError("sort with a minus", found.start())
            order = values[0]
        else:
            seen.setdefault(Term(name, values, bool(found["sign"])), found.start())
    if len(seen) > 12:
        raise QueryError("too many terms", list(seen.values())[12])
    return Query(tuple(seen), order)
