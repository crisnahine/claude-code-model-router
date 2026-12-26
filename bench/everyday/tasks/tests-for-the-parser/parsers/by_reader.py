"""The search box, read by a class that walks over the text (docs/search.md)."""
import datetime
import string

from pigeonhole.terms import Query, QueryError, Term

ORDER = "a list always has an order"


class Reader:
    LIMIT = 12
    KNOWN = {"from": None, "to": None, "tag": None, "status": {"open", "waiting", "closed"}, "before": None, "after": None,
             "sort": {"newest", "oldest", "waiting"}}

    def __init__(self, text):
        self.text = text
        self.place = 0
        self.found = []
        self.order = None
        self.faults = []

    def peek(self, ahead=0):
        return self.text[self.place + ahead] if self.place + ahead < len(self.text) else ""

    def read(self):
        while self.peek():
            if self.peek().isspace():
                self.place += 1
            else:
                self.term()
        if self.faults:
            position, why = max(self.faults)
            raise QueryError(f"Can't read this search ({why})", position)
        return Query(tuple(self.found), self.order or "newest")

    def term(self):
        begin = self.place
        negated = self.peek() == "-" and self.peek(1).strip() != ""
        self.place += negated
        field = self.field()
        if self.peek() == '"':
            values = [self.phrase((begin, ORDER) if negated and field == "sort" else (self.place, "a quotation mark too few"))]
        else:
            stop = self.place
            while stop < len(self.text) and not self.text[stop].isspace():
                stop += 1
            values = [self.text[self.place:stop]]
            self.place = stop
            if field in ("tag", "status"):
                values = values[0].split(",")
        kept = []
        for value in values:
            if value and value.lower() not in kept:
                kept.append(value.lower())
        if field is None:
            if kept:
                self.keep(Term("text", tuple(kept), negated), begin)
        elif not kept:
            self.faults.append((begin, "nothing behind the colon"))
        elif self.KNOWN[field] and set(kept) - self.KNOWN[field]:
            self.faults.append((begin, "no such choice"))
        elif field == "sort":
            if negated:
                self.faults.append((begin, ORDER))
            self.order = kept[0]
        elif field in ("before", "after"):
            day = self.day(kept[0])
            if day is None:
                self.faults.append((begin, "no such day"))
            else:
                self.keep(Term(field, (day,), negated), begin)
        else:
            self.keep(Term(field, tuple(kept), negated), begin)

    def keep(self, term, begin):
        if term not in self.found:
            self.found.append(term)
            if len(self.found) == self.LIMIT + 1:
                self.faults.append((begin, "too long"))

    def field(self):
        name, colon, _ = self.text[self.place:].partition(":")
        if colon and name.lower() in self.KNOWN:
            self.place += len(name) + 1
            return name.lower()
        return None

    def phrase(self, fault):
        """What stands in the quotes that begin here. `fault` is what to report when they have no end."""
        self.place += 1
        out = ""
        while self.peek() != '"':
            if not self.peek():
                raise QueryError(f"Can't read this search ({fault[1]})", fault[0])
            if self.peek() == "\\" and self.peek(1) and self.peek(1) in '"\\':
                self.place += 1
            out += self.peek()
            self.place += 1
        self.place += 1
        return out

    @staticmethod
    def day(value):
        parts = value.split("-")
        if [len(part) for part in parts] != [4, 2, 2] or set("".join(parts)) - set(string.digits):
            return None
        try:
            return datetime.date(*(int(part) for part in parts))
        except ValueError:
            return None


def parse(text):
    return Reader(text).read()
