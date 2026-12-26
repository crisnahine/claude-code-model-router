"""Finds the cases that fit a search (docs/cases.md, "How a search looks at a case")."""


def _fits_value(case, field, value):
    if field == "text":
        return value in case.subject.lower() or any(value in message.text.lower() for message in case.messages)
    if field == "from":
        return value in case.sender.lower() or value in case.address.lower()
    if field == "to":
        return value in case.mailbox.lower()
    if field == "tag":
        return value in case.tags
    if field == "status":
        return value == case.status
    if field == "before":
        return case.received.date() < value
    if field == "after":
        return case.received.date() >= value
    raise ValueError(f"unknown field {field!r}")


def fits(case, query):
    """Whether a case fits every term of a Query."""
    return all(any(_fits_value(case, term.field, value) for value in term.values) != term.negated for term in query.terms)


def in_order(cases, order):
    newest = sorted(cases, key=lambda case: case.received, reverse=True)
    if order == "newest":
        return newest
    if order == "oldest":
        return sorted(cases, key=lambda case: case.received)
    ours = [case for case in newest if case.waiting_since()]
    return sorted(ours, key=lambda case: case.waiting_since()) + [case for case in newest if not case.waiting_since()]


def find(cases, query):
    """The cases that fit, in the order that the Query asks for."""
    return in_order([case for case in cases if fits(case, query)], query.sort)
