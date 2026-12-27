"""What is new in each book since the last sync."""
from ..books.errors import TokenExpired


class News:
    """What one book reported. `token` is from before the sync wrote anything, so that whatever people do from now on is
    in the next answer. Our own writes are in it as well, and there the entry is as the sync left it."""

    def __init__(self, book, token):
        self.book = book
        try:
            answer, self.whole = book.changes(token), token is None
        except TokenExpired:
            answer, self.whole = book.changes(), True
        self.entries = {entry["id"]: entry for entry in answer["entries"]}
        self.deleted = set(answer["deleted"])
        self.token = answer["token"]

    def names(self, entry_id):
        """Whether anything can have happened to an entry that was there after the last sync."""
        return entry_id in self.entries or entry_id in self.deleted or self.whole

    def now(self, entry_id):
        """The entry as it is, or None where it was deleted."""
        if entry_id in self.deleted or self.whole and entry_id not in self.entries:
            return None
        return self.entries.get(entry_id) or self.book.get(entry_id)
