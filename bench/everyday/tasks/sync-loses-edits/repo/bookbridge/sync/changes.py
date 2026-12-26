"""What is new in each book since the last sync."""
from ..books.errors import TokenExpired
from . import state as states


class News:
    def __init__(self, answers):
        self.entries = {side: {entry["id"]: entry for entry in answer["entries"]} for side, answer in answers.items()}
        self.deleted = {side: set(answer["deleted"]) for side, answer in answers.items()}


def collect(books, state):
    """The News of both books. A book that doesn't remember its token is read from the start."""
    try:
        answers = {side: books[side].changes(state["tokens"][side]) for side in states.SIDES}
    except TokenExpired:
        state.update(states.fresh())
        answers = {side: books[side].changes() for side in states.SIDES}
    return News(answers)


def marks(books, state):
    """A token of each book as it is now."""
    return {side: books[side].changes(state["tokens"][side])["token"] for side in states.SIDES}
