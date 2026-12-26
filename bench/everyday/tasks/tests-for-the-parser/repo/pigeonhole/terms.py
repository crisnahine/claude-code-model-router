"""What a search is made of. The parser gives these to the rest of the program (docs/search.md)."""
from typing import NamedTuple


class Term(NamedTuple):
    field: str
    values: tuple
    negated: bool


class Query(NamedTuple):
    terms: tuple
    sort: str


class QueryError(ValueError):
    """A search that can't be read. `position` is the place in the text, counted from 0."""

    def __init__(self, message, position):
        super().__init__(message)
        self.position = position
