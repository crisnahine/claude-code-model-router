"""Reads what people type into the search box. docs/search.md says what comes out."""
import datetime
import re

from pigeonhole.terms import Query, QueryError, Term

CHOICES = {"status": ("open", "waiting", "closed"), "sort": ("newest", "oldest", "waiting")}
FIELDS = ("from", "to", "tag", "status", "before", "after", "sort")
SEVERAL = ("tag", "status")
DAYS = ("before", "after")
MOST_TERMS = 12

_FIELD = re.compile(r"([a-z]+):", re.IGNORECASE)
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def parse(text):
    """The Query for a text. Raises QueryError."""
    terms, sort, at = [], "newest", 0
    while True:
        at = _after_space(text, at)
        if at == len(text):
            return Query(tuple(terms), sort)
        start = at
        negated = text[at] == "-" and at + 1 < len(text) and not text[at + 1].isspace()
        if negated:
            at += 1
        field, at = _field(text, at)
        quoted = text[at:at + 1] == '"'
        raw, at = _phrase(text, at) if quoted else _word(text, at)
        if field == "text":
            if not raw:
                continue
            term = Term(field, (raw.lower(),), negated)
        else:
            values = _values(field, raw.lower(), quoted, start)
            if field == "sort":
                if negated:
                    raise QueryError("An order can't be left out", start)
                sort = values[0]
                continue
            term = Term(field, values, negated)
        if term in terms:
            continue
        if len(terms) == MOST_TERMS:
            raise QueryError(f"That's more than {MOST_TERMS} things to look for", start)
        terms.append(term)


def _after_space(text, at):
    while at < len(text) and text[at].isspace():
        at += 1
    return at


def _field(text, at):
    """The field that begins here and the place of its value. Without one, the field "text" and the same place."""
    found = _FIELD.match(text, at)
    if found and found.group(1).lower() in FIELDS:
        return found.group(1).lower(), found.end()
    return "text", at


def _word(text, at):
    end = at
    while end < len(text) and not text[end].isspace():
        end += 1
    return text[at:end], end


def _phrase(text, at):
    """What stands between the quotation mark here and the one that closes it, and the place behind that."""
    out, here = [], at + 1
    while here < len(text):
        char = text[here]
        if char == '"':
            return "".join(out), here + 1
        if char == "\\" and text[here + 1:here + 2] in ('"', "\\"):
            here += 1
            char = text[here]
        out.append(char)
        here += 1
    raise QueryError("This quotation mark is never closed", at)


def _values(field, raw, quoted, start):
    parts = raw.split(",") if field in SEVERAL and not quoted else [raw]
    parts = list(dict.fromkeys(part for part in parts if part))
    if not parts:
        raise QueryError(f"{field}: needs a value right behind the colon", start)
    for part in parts:
        if part not in CHOICES.get(field, (part,)):
            raise QueryError(f"{field}: is one of {', '.join(CHOICES[field])}", start)
    if field in DAYS:
        return (_day(parts[0], start),)
    return tuple(parts)


def _day(value, start):
    if _DAY.fullmatch(value):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            pass
    raise QueryError("A day looks like 2026-03-01", start)
